# Cache browsing, settle against Postgres

At a peak load of 4,200 requests per second, every price lookup in `checkout-pricing`, a Go HTTP pricing API, hit Postgres directly. During a seven-day production capture, the Postgres primary’s CPU averaged 78% at peak, and p99 read latency was 142 ms.

The engineering question was which pricing reads could use cached values and which needed a direct database lookup. Two seven-day production captures show the performance change; a flash-promotion incident exposes the freshness limit. Those observations support a decision about read routing, not a general claim that caching is suitable for every pricing operation.

## A faster lookup still needs a freshness policy

The first change added an in-process LRU cache with a 90-second TTL. During the next seven-day production window, Postgres CPU dropped to 31%, and p99 read latency dropped to 19 ms.

Those results made the cache useful for reducing database load and read latency under the observed production conditions. The tradeoff was that a cached price could remain available until invalidation or expiry. The performance measurements did not establish that this freshness policy was acceptable for checkout.

A flash promotion exposed that distinction. `redis-pub-02` dropped a `price_updated` event without alerting. The service relied on the 90-second TTL as its fallback, and 312 checkout orders were quoted stale prices over a 47-second window.

The observed consequence was stale quotes. The incident notes do not establish incorrect final charges. That distinction matters when deciding where to bypass the cache: browsing, quoting, and settlement have different roles, even when each operation reads a price.

## Route reads according to their purpose

The shipped fix kept the 90-second TTL for catalog browsing and shortened the TTL for promotional SKUs to five seconds. The fix also added explicit write-through invalidation on `price_updated` and drop-counter alerting.

Final checkout settlement reads now bypass the cache completely and hit Postgres directly. Settlement reads represent approximately 6% of total reads. This routing gives settlement a direct database lookup while retaining caching for browsing. The tradeoff is continued Postgres work for settlement; the supplied measurements do not quantify database CPU or latency after this fix.

For a catalog lookup, the following Go method returns a cache hit or loads and caches the Postgres price with the appropriate TTL. For settlement, the method goes directly to Postgres. The service’s existing cache, database adapter, and `Price` type are assumed.

```go
func (s *Service) Lookup(
    ctx context.Context,
    sku string,
    promo, settlement bool,
) (Price, error) {
    if settlement {
        return s.postgres.Lookup(ctx, sku)
    }

    if price, ok := s.cache.Get(sku); ok {
        return price, nil
    }

    price, err := s.postgres.Lookup(ctx, sku)
    if err != nil {
        return price, err
    }

    ttl := 90 * time.Second
    if promo {
        ttl = 5 * time.Second
    }
    s.cache.Set(sku, price, ttl)
    return price, nil
}
```

The settlement branch runs before any cache access. The browsing branch selects the TTL when storing a fetched price. Event-driven invalidation and drop-counter alerting belong to the accompanying update path and are not shown here.

The five-second promotional TTL is an expiry policy, not a measured end-to-end freshness guarantee. The incident demonstrates why missed-event detection matters alongside expiry; no subsequent freshness measurements were supplied.

## Measure the SQLite proposal before choosing it

One engineer estimated that moving catalog reads to local SQLite read replicas could cut infrastructure spend by 40%. That estimate remains unverified: nobody has measured baseline spend, replication lag, or build cost. Without the spending baseline and proposed replacement costs, the claimed reduction cannot be checked.

Before choosing SQLite replicas, measure those costs and replication lag against the catalog’s freshness requirements. Keep settlement reads on the direct Postgres path while evaluating whether another catalog-serving architecture earns its additional complexity.

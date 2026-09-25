# Where a technical article loses its reader

Research note for the `developer-writer` core. It analyses concrete reader
failures in one published article, states which part of the failure class a
deterministic checker can decide and which part it cannot, and records the
measurement that settled that split.

## 1. The paragraph that started this

The Russian version of the field-name alias token study opens the section on
per-transition cost with three sentences:

> Экономия на ответе не становится экономией на сессии, пока не окупит то, что
> агенту пришлось прочитать ради самого этого перехода. Разовый расход
> перехода равен тому, что нужно его цели и не было нужно его источнику. То,
> что нужно обеим ступеням, утоплено с двух сторон и сокращается.

Every number behind those sentences is correct, and the table two paragraphs
later states the same accounting in a form a reader can check. The prose in
between is still unreadable on the first pass. Four separate things go wrong,
and they are worth naming separately because they have different fixes.

**No one acts.** The grammatical subject of the first sentence is `экономия`,
of the third `то, что нужно обеим ступеням`. Neither is a thing the reader can
picture. The agent, the query layer and the schema reply — the three things
that actually do something in this system — appear only inside subordinate
clauses, or not at all. The rewrite that works names them: *агент читает ответ
со схемой один раз; после этого урезанный запрос не стоит ему ничего сверх.*

**The objects are placeholders.** `то, что агенту пришлось прочитать`,
`тому, что нужно его цели`, `то, что нужно обеим ступеням` — three headless
references in three sentences. Each one is a thing the reader has to
reconstruct from the surrounding argument before the sentence means anything.
The paragraph itself never names it; the next paragraph does, one sentence
after the fact: it is the schema reply, 535 tokens for this scenario. `его
цели` and `его источнику` point at a possessor that the sentence never
introduces — the transition's target step and source step.

**The accounting is claimed, not laid out.** `не окупит`, `равен`, `утоплено с
двух сторон`, `сокращается` state a balance: what is charged once, what is
paid on both sides of a transition, what therefore cancels. Not one of those
four sentences names both sides of its own comparison or the quantity being
compared. The table that follows does exactly that, in five columns, and it is
readable — which is the evidence that the defect is in the prose and not in
the material.

**The causal chain is built out of nouns.** `Разовый расход перехода равен
тому, что нужно его цели` is a copula joining two abstractions. Russian states
this kind of cause with a verb and a doer: *переход стоит ровно столько,
сколько агенту придётся прочитать дополнительно.* The noun-chain form reads as
a translation of a structure the language does not use, even though every word
in it is Russian, so the existing word-choice invariant cannot see it.

The same four failures recur elsewhere in the article: `Те числа оценивали
обращение к схеме, за которое агент уже заплатил на другой стороне того же
самого перехода, и они отзываются`; `Есть рамка, которую эта лестница не
выдерживает, и её стоит назвать, потому что тянутся все именно к ней`;
`Что уцелело, то уже и полезно`.

## 2. What a checker can decide, and what it cannot

The obvious mechanical candidate is the headless-reference construction
itself: `то/того/тому/тем/том` followed by `что/чего/чему/чем`, and its English
counterparts `what`, `that which`, `the thing that`. It is closed-class, cheap
to match, and it fires on all three seed sentences.

It also fires on prose that reads perfectly well. Measured over the pinned
Russian corpus in `fixtures/blog/ru` plus the article under analysis:

| Text | Hits | Words | Per 1000 words |
| --- | ---: | ---: | ---: |
| `agent-ready-website.md` | 4 | 1243 | 3.22 |
| `cocoaskills.md` | 0 | 1267 | 0.00 |
| `codex-goal-token-burn.md` | 2 | 4821 | 0.41 |
| `instruction-markers-as-diagnostics.md` | 0 | 1209 | 0.00 |
| `semantic-core-instead-of-phrasebooks.md` | 0 | 1206 | 0.00 |
| `field-name-alias-token-study.ru.md` | 10 | 3474 | 2.88 |

The article that fails its reader is not the one with the highest density, and
the hits inside the good texts are hits a rewrite should keep:
*каждый discovery-документ обязан указывать на то, что отвечает*,
*уровни выше описывают то, что видит вызывающая сторона*,
*в зависимости от того, что произошло до него*. In each of those the relative
clause names a doer and a concrete action, so the placeholder costs the reader
nothing. In the seed sentences the relative clause resolves into another
abstraction, and that difference needs morphology and sense, not a regular
expression.

**Conclusion, and the bound this project accepts:** the construction is a
symptom, not the defect. No deterministic checker in this repository judges
whether a text is readable, and no gate here is run against an article to
decide that question. The four failures above are stated as runtime invariants
and judged qualitatively through cases, exactly as §4 of `docs/method.md`
allows for invariants that change the text but resist mechanical checking.

What a checker can decide is the **integrity of the contrastive evidence** for
those invariants: that a control labelled as a violation carries the symptom it
claims to carry, that the paired precise alternative does not carry it, that
the alternative is in the same language as the original, that it survives the
word-choice gate, and that it did not buy its clarity by dropping a number or
an identifier the original stated. That is what `tools/gate_case_samples.py`
checks, and its §3b entry in `docs/method.md` states the same bound.

## 3. What went into the core

Two invariants, both written for the runtime plane in plain language, neither
of them a list of banned phrases and neither of them a rule about sentence
length:

- **Named actor and action.** Every claim says which thing acts and what it
  does, rather than pointing at it with a stand-in phrase the reader has to
  resolve from the surrounding argument; a cause is stated the way the
  article's own language states a cause.
- **Stated comparison and accounting.** Where the text says one thing costs,
  saves, equals, exceeds, repays or cancels another, both sides and the
  quantity are laid out where that claim is made.

Both survive the extraction criterion: a rewrite that follows either one keeps
different content — the actors, the quantity, the baseline — than a rewrite
that does not, on the paragraph above and on the held-out examples in
`cores/developer-writer/cases/`.

Neither invariant asks for shorter sentences, simpler vocabulary, or fewer
technical terms. The rewrite of the seed paragraph is not shorter than the
original and keeps every measured number, because the sample gate refuses a
contrastive pair whose clear side quietly dropped one.

The checked-in control for that paragraph is a splice, and its `source` field
says so: the three sentences above, then the session-constants sentence that
closes the next paragraph, with the two sentences between them left out — one
of those two is the sentence that names the agent. The figures therefore
arrive in the control without the actor, which is the shape the invariant is
about. Whether a rewrite keeps a figure is decided by the gate; whether it
attributes the figure to the right step of the ladder, and whether the
arithmetic between its figures holds, is the reviewer's judgement, and the
first revision of these pairs failed exactly that judgement while passing every
mechanical check.

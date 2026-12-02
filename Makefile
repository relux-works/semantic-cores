BIN ?= /tmp/semcore
CORE ?= developer-writer

.PHONY: build vet test test-race check spec-sync clean

build:
	go build -o $(BIN) ./cmd/semcore

vet:
	go vet ./...

test:
	go test -count=1 ./...

test-race:
	go test -race -count=1 ./...

check: build
	$(BIN) check --project . --core $(CORE)

spec-sync:
	axiloom spec sync --commit

clean:
	rm -f $(BIN)

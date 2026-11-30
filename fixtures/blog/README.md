# Pinned Relux Works blog fixtures

This directory is an offline, byte-for-byte snapshot of the Markdown post
sources from <https://github.com/relux-works/blog> at commit `11e8ecbab8bede3c3df0f34b9361ee26e68c4762`, dated 2026-09-16.
Files are grouped by their original language; translations are retained as
separate originals rather than merged or rewritten.

The upstream repository states: "© 2026 RELUX WORKS LLC. Content may be quoted
with attribution and a link." That upstream content notice applies to these
fixtures. The surrounding `semantic-cores` repository remains licensed under
the Apache License, Version 2.0.

Reproduce the snapshot from the pinned commit:

```bash
go run ./cmd/semcore pin-fixtures 11e8ecbab8bede3c3df0f34b9361ee26e68c4762 fixtures/blog
go run ./cmd/semcore verify-fixtures fixtures/blog
```

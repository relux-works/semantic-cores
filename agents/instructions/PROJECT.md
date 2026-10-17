# semantic-cores project instructions

## What this repository is

A collection of writing semantic cores: small sets of behavioral invariants that
describe how a specific kind of human writer builds a text, instead of universal
"good writing" rule lists. The method comes from the Relux Works article
"A Semantic Core Instead of a Phrasebook"
(https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/) and the
public evidence in https://github.com/relux-works/taxonomy-research.

The first core is `developer-writer`: a strong developer writing technical
publications at the level of the Relux Works blog (https://github.com/relux-works/blog).

## Working sequence per core

1. Research writing best practices for the text kinds the core targets; persist
   findings as board resources or `docs/research/`, never only in chat.
2. Extract the semantic core: plain-language behavioral invariants in `CORE.md`
   (runtime plane). Only rules that change the produced text belong there.
3. Keep evaluation metadata out of the runtime plane: stable contract IDs and
   readable keys live in an eval-only `taxonomy.json`; cases carry readable keys
   only; a resolver joins them at report time and fails closed on unknown or
   duplicate keys.
4. Write tests and gates before claiming anything. Every gate must be shown to
   fail on a known violation.
5. Rewrite the original blog posts with the core and compare against the
   originals with a stated protocol; claim "not worse" or "better" only with
   evidence, models, repetitions, controls and limitations reported.

## Boundaries

- Live model calls need explicit opt-in, credentials and a separate output
  directory. Nothing in this repository authorizes new model calls by default.
- Public artifacts and cores are written in English. Rewritten articles keep the
  original language of each post (EN and RU).
- Track every change on the local `task-board` before implementing it; the
  board, agent runtime and `LOGBOOK.md` stay local and ignored.
- Commits are author-signed (the relux-works remote URL selects the signing
  identity). Delivery is branch -> PR -> review -> exact-head landing.

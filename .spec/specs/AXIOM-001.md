# AXIOM-001: Semantic Core Method & Runtime/Eval Plane Separation

<!-- axiloom-spec-sync: key=AXIOM-001 type=axiom state=accepted rev_no=1 rev_id=rev_jwsfh7xvk3ig7aga53seayxyye -->

> **Key:** `AXIOM-001` · **Type:** `axiom` · **State:** `accepted` · **Support:** `supported` · **Revision:** `r1` (`rev_jwsfh7xvk3ig7aga53seayxyye`)
> **Supports:** [ADR-001](./ADR-001.md), [SPEC-001](./SPEC-001.md), [SPEC-002](./SPEC-002.md), [SPEC-005](./SPEC-005.md), [SPEC-006](./SPEC-006.md)

Foundational invariants derived from Relux Works 'A Semantic Core Instead of a Phrasebook', 'Instruction Markers as Diagnostics', taxonomy-research, and docs/method.md:
1. Compact behavioral invariants: each core targets one writer and one text family; CORE.md stays small enough to load whole in runtime context without competing for context budget (reference benchmark: Pohuy PR #21 at 2,694 B / 57 lines; historical Caveman core 4,494 B).
2. Strict runtime/eval plane separation: stable contract IDs, taxonomy keys, case labels, coverage matrices, and eval-harness routing NEVER enter runtime CORE.md or writer SKILL.md. Experimental diagnostic markers belong only in reversible, hash-pinned eval copies.
3. Extraction criterion: a candidate rule enters CORE.md only if following vs violating it observably changes the produced text; generic quality advice and rubric patches belong out of runtime.
4. Fail-closed eval & honest claims: resolver joins readable case keys to taxonomy IDs and fails closed on unknown/duplicate keys or missing controls; comparative claims ('not worse'/'better') require pinned fixtures, core-off controls, blinding, named model snapshots, repetitions, and candid reporting of negative/incomplete results.
5. Public repo hygiene (relux-works/semantic-cores): zero personal machine paths, internal hostnames, private notes, or credentials in tracked files.

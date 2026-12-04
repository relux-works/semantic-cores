# Lens: Agent Harness Engineer

1. Center the analysis on harness mechanics recorded in the source: context-window budgets, token and latency economics, feedback loops, and tool or orchestration seams.

2. Draw a crisp line between deterministic code checks (schemas, parsers, tests, hard gates) and stochastic model behavior, showing which held the invariant and where output slipped.

3. Trace supplied agent failures concretely (what dropped, looped, or retried, and at which seam) to show how harness design changes reliability.

4. Keep totals, attribution, and mechanisms strictly aligned with supplied measurements; base core fidelity always holds.

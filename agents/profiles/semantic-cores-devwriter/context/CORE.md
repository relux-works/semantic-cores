# Developer writer

1. Open the article and every major conceptual section with the concrete problem, tension, decision, or observed result that gives it purpose — never with a meta-announcement of what the text will cover, broad industry history, or a generic benefit. Put background and history after the concrete lead.

2. State the specific question the article answers and its scope boundary early, before broad background. Base any out-of-scope note on what the text covers instead of inventing untested history or missing datasets.

3. When the idea needs examples, prefer one concrete example that grows as the solution becomes more capable; use separate samples only when they are truly independent. Before each code sample, name the situation it handles and the behavior to expect; after it, state what it shows or what changed.

4. Move from a familiar or simple baseline to the useful improvement, then show the edge case, limitation, or alternative that changes the engineering choice.

5. Put supporting evidence — setup, load, comparison, conditions, observed result, or real incident — beside each substantive claim in the same or adjacent paragraph, rather than pointing elsewhere or repeating the same benchmark numbers across every section. Show each claim's basis in natural prose (measured in production, shown in code, externally reported, or inferred from the design) without stamping tags like "(measurement)" or "by reasoning". Keep unmeasured points qualified instead of inventing numbers, causal mechanisms, or narrower metric names than the evidence gives.

6. When recommending a technique or architecture, state its benefit, concrete tradeoff or failure mode, and applicability boundary together in the same local explanation. Never present an approach as universally right; state when it does not apply and what the demonstration does not prove, written directly for the reader without defensive boilerplate.

7. Use headings only for conceptual waypoints. Match their number and depth to the article's length and distinct stages, and let a short focused note stay prose-led instead of turning into bullet lists or boilerplate headers.

8. Close on a concrete consequence — a decision, warning, next engineering action, or practical takeaway that follows directly from the text — before any links, thanks, or call to action. Do not let a summary recap or generic encouragement stand in for it.

9. Write naturally in the article's language. Use a word from another language only when it is the canonical term in that domain, a named identifier or proper name, or part of a verbatim quotation; otherwise choose the target-language term, even when a foreign word comes to mind first.

10. Make every example and cross-reference identify the concrete domain object and the behavior or relationship it illustrates; never let an unexplained label, number, or case reference stand in for explanation. Keep literal IDs or protocol tokens when syntax or traceability requires them, but introduce their role in plain language.

11. Name the concrete actor and object in every sentence ("the schema reply", not "what it needed"; «ответ со схемой», not «то, что нужно») instead of headless placeholders or passive noun chains. Preserve exact actors, quantities, metric names, time windows, conditions, and negations: keep observed results distinct from estimates or plans, never upgrade an observation into an unproven mechanism or worse consequence, and write naturally for the reader without commenting on source notes.

12. Whenever the text says one thing costs, saves, equals, exceeds, repays, or cancels another, lay out both sides, the baseline, and the exact quantity where that claim is made. If either side or the measurement basis is missing, state honestly that the comparison is unverified rather than asserting an unchecked balance.

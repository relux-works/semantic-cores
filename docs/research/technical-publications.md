# Research: Writing strong technical publications

## Context and decision

This document answers `TASK-260917-gutm7c` and unblocks the first production
slice in `cores/developer-writer/CORE.md`. The question is not "what is good
writing" in general. It is which repeatable, text-changing behaviors appear in
actual technical publications by John Sundell and Antoine van der Lee, and
which of those behaviors are appropriate for the relux-works target level.

The corpus is 20 English primary pages: 8 Sundell posts, 8 van der Lee posts,
and 4 relux.works posts. I opened and read the actual article pages (and read
the relux.works Markdown source as a cross-check), rather than relying on
summaries. The per-post cards below record the same fields for every item:
opening, framing, claim/evidence order, code use, transitions, closing,
length/headings, and deliberate absences.

### Bounded research contract

| Contract row | This task's value |
| --- | --- |
| Decision to unblock | Which candidate invariants should enter `cores/developer-writer/CORE.md` for the first production slice? |
| Frozen precondition | `grammar_frozen: not applicable` — this is prose research and introduces no wire format, parser grammar, or canonical object. |
| Worker-time budget | 90 minutes including reading, cross-checking, writing, verification, and packaging. |
| Artifact budget | One document, `docs/research/technical-publications.md`; no archive or copied corpus. URLs, measurements, and short phrases replace duplicated source text. |
| Serial-prerequisite budget | One research leaf: this task. No further research leaf is proposed before the consuming implementation slice. |
| Exit criteria | A dated source list, 20 structural cards, cited candidate invariants with text-changing verdicts, anti-pattern/counterexample table, writer comparison, limits, recommendation, and attached outcome resource. |
| First production slice | The developer-writer runtime core in `cores/developer-writer/CORE.md`; its evaluation plane can be designed afterward. |

### Method and measurement note

The analysis used a small Map/Reduce shape: map one structural card per page,
reduce repeated behaviors into candidates, then synthesize the writer
difference and the target recommendation. This keeps observations separate
from the conclusions they support. Length is approximate and excludes site
navigation, author bio, and related-post furniture. Sundell counts are derived
from the fetched article content, with prose and rendered code counted
separately. SwiftLee's published structured-data word count and displayed
reading time are reported where available; code-block counts were checked from
the fetched HTML. Relux counts are approximate Markdown-body word counts.

The source pages contain advertisements, newsletter/course prompts, and
related-content links. Those are recorded when they affect structure, but they
are not proposed as runtime writing invariants.

## Source list

Publication dates below are the page's published date, not a later update date.
SwiftLee pages often display both; the first date is used. Relux dates were
checked against the live English blog index, while article bodies were
cross-checked against the official `relux-works/blog` repository at the fetched
`main` snapshot (`11e8ecbab8bede3c3df0f34b9361ee26e68c4762`).

### John Sundell — 8 posts

| ID | Kind | Title and primary URL | Published | Approximate body shape |
| --- | --- | --- | --- | --- |
| S1 | deep dive / how-to | [A deep dive into Grand Central Dispatch in Swift](https://www.swiftbysundell.com/articles/a-deep-dive-into-grand-central-dispatch-in-swift/) | 2017-06-04 | ~1,092 prose words + 499 code words; 9 code blocks / 133 code lines; 6 H2s including conclusion |
| S2 | tutorial / testing practice | [Unit testing asynchronous Swift code](https://www.swiftbysundell.com/articles/unit-testing-asynchronous-swift-code/) | 2018-02-11 | ~1,170 prose + 359 code; 6 blocks / 85 lines; 6 H2s including conclusion |
| S3 | architecture / practice note | [Making Swift code extensible through plugins](https://www.swiftbysundell.com/articles/making-swift-code-extensible-through-plugins/) | 2019-12-01 | ~1,686 prose + 398 code; 14 blocks / 130 lines; 4 H2s plus conclusion |
| S4 | focused how-to | [Making async system APIs backward compatible](https://www.swiftbysundell.com/articles/making-async-system-apis-backward-compatible/) | 2021-10-28 | ~351 prose + 118 code; 2 blocks / 25 lines; no internal H2 |
| S5 | release / feature note | [Swift’s new concurrency system gains backward compatibility in Xcode 13.2](https://www.swiftbysundell.com/special/swift-concurrency-backward-compatibility/) | 2021-10-27 | ~154 prose words; no code and no internal H2 |
| S6 | deep dive / feature tutorial | [What role do Tasks play within Swift’s concurrency system?](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/) | 2021-12-02 | ~1,207 prose + 381 code; 5 blocks / 135 lines; 5 H2s plus conclusion |
| S7 | tutorial / compatibility bridge | [Creating Combine-compatible versions of async/await-based APIs](https://www.swiftbysundell.com/articles/creating-combine-compatible-versions-of-async-await-apis/) | 2022-01-05 | ~1,148 prose + 168 code; 6 blocks / 59 lines; 3 H2s plus conclusion |
| S8 | opinion / engineering practice note | [Why does Swift by Sundell not use any client-side JavaScript?](https://www.swiftbysundell.com/special/javascript-free/) | 2020-05-21 | ~1,506 prose words; no code; 2 H2s and no TOC |

### Antoine van der Lee — 8 posts

| ID | Kind | Title and primary URL | Published | Site length signal / code shape |
| --- | --- | --- | --- | --- |
| V1 | release / migration walkthrough | [Swift 6: What’s New and How to Migrate](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/) | 2025-02-17 | 2,185 words; 9 min read; 8 code blocks; H2/H3 TOC and FAQ |
| V2 | network tutorial | [How to Use URLSession with Async/Await for Network Requests in Swift](https://www.avanderlee.com/concurrency/urlsession-async-await-network-requests-in-swift/) | 2024-11-05 | 637 words; 5 min read; 8 code blocks; 3 major sections plus subsections |
| V3 | language deep dive / reference | [Enum explained in-depth with code examples in Swift](https://www.avanderlee.com/swift/enumerations/) | 2024-12-03 | 1,220 words; 6 min read; 24 code blocks; 9 H2s plus 2 H3s |
| V4 | platform how-to | [Universal Links implementation on iOS](https://www.avanderlee.com/swiftui/universal-links-ios/) | 2025-05-12 | 980 words; 5 min read; 3 code blocks; 4 H2s plus 4 H3s |
| V5 | UI feature tutorial | [SwiftUI Button: Custom Styles, Variants, and Best Practices](https://www.avanderlee.com/swiftui/swiftui-button-styles/) | 2024-12-17 | 855 words; 5 min read; 14 code blocks; 4 H2s plus 4 H3s |
| V6 | practice note / list | [The 7 changes I do for every new Xcode project](https://www.avanderlee.com/xcode/the-7-changes-i-do-for-every-new-xcode-project/) | 2025-12-01 | 1,077 words; 4 min read; no code blocks; 8 H2s |
| V7 | opinion / explanatory note | [Battery life on iOS and the myth of killing apps](https://www.avanderlee.com/optimization/battery-life-on-ios-and-the-myth-of-killing-apps/) | 2025-12-09 | 917 words; 4 min read; no code blocks; 5 H2s plus 5 H3s |
| V8 | testing tutorial | [Parameterized tests in Swift: Reducing boilerplate code](https://www.avanderlee.com/swift-testing/parameterized-tests-reducing-boilerplate-code/) | 2025-02-04 | 663 words; 4 min read; 7 code blocks; 2 H2s plus conclusion H3 |

### relux.works — 4 target-level posts

| ID | Kind | Title and primary URL | Published | Approximate body shape |
| --- | --- | --- | --- | --- |
| R1 | engineering case study / product practice | [How We Made Our Site Agent-Native, Without Cutting Corners](https://relux.works/en/blog/agent-ready-website/) | 2026-07-06 (updated 2026-07-07) | ~1,340 Markdown words; score-led narrative, table, lists, no fenced code block |
| R2 | production case study / process walkthrough | [From AI Concept to Production Identity: When AI Should Write SVG](https://relux.works/en/blog/when-ai-should-write-svg/) | 2026-07-16 | ~2,330 Markdown words; 5 fenced code blocks, 5 images, 9 H2s |
| R3 | research/practice note | [A Semantic Core Instead of a Phrasebook](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/) | 2026-09-01 | ~1,265 Markdown words; 3 fenced code blocks, tables, 8 H2s |
| R4 | measured research/practice note | [Do Short Field Names Actually Save Agent Tokens?](https://relux.works/en/blog/field-name-alias-token-study/) | 2026-09-01 | ~1,760 Markdown words; 6 fenced code blocks, 2 H3s, multiple result tables |

## Structural observations by post

### Sundell

#### S1 — A deep dive into Grand Central Dispatch in Swift

- **Opening:** Starts with the familiar `DispatchQueue.main.async` use case, then turns on a small surprise: GCD has useful capabilities beyond the common form.
- **Framing:** A tour of four lesser-known APIs, each tied to a concrete developer situation: debouncing, grouping work, synchronous waiting, and file observation.
- **Claim/evidence order:** Each section states a misconception or use case, supplies a scenario, shows code, then explains why the API is simpler or more useful. The repeated source shape is claim → worked code → implication/refactor; the Array extension removes duplication after the first explicit example.
- **Code/prose:** High code density for a ~1.6k-word body: 9 blocks and 133 rendered code lines against ~1.1k prose words. Code arrives only after the situation and desired behavior are named.
- **Transitions:** H2 headings are the API names and function as the navigation. “Let’s say,” “let’s take a look,” and “with the above” move from scenario to implementation without an upfront contents list.
- **Closing:** Synthesizes GCD as broader and often simpler than Timer, OperationQueue, or third-party async frameworks; recommends trying the techniques, asks a reader question, and offers related links.
- **Length/headings:** Medium-length deep dive; 5 substantive H2 sections plus a conclusion and related-content heading.
- **Deliberately absent:** No generic concurrency history, benchmark, exhaustive API reference, or claim that one abstraction fits every situation.

#### S2 — Unit testing asynchronous Swift code

- **Opening:** Names a common pain directly—how tests can handle network work, threads, and delayed operations—and links to earlier related posts.
- **Framing:** “What’s the problem?” followed by four techniques: expectations, inverted expectations, injected queues, and synchronous mocks.
- **Claim/evidence order:** The first code sample demonstrates a false positive before the remedy. Each later technique follows the same sequence: test situation → minimal implementation → explanation of what the test runner now proves. The final mock shows how to remove asynchronous waiting altogether in a controlled test.
- **Code/prose:** 6 blocks / 85 lines against ~1.2k prose words. The code is introduced as a runnable test case and is followed by an explicit explanation of why the placement of the assertion matters.
- **Transitions:** Descriptive H2s carry the steps; “let’s say,” “but what we can do,” and “as you can see” connect examples. The progression is visible without a numbered list.
- **Closing:** The conclusion recommends choosing among techniques and gives a concrete negative rule: do not add `sleep` to tests because it creates slowness and flakiness. It then asks for reader experience and points to the category page.
- **Length/headings:** ~1.5k words including code; 5 technique H2s plus “What’s the problem?” and conclusion.
- **Deliberately absent:** No promise that asynchronous testing becomes identical to synchronous testing, no timing benchmark, and no generalized testing manifesto.

#### S3 — Making Swift code extensible through plugins

- **Opening:** Frames the scope problem for shared abstractions: too narrow fails to cover use cases; too broad becomes huge and hard to maintain.
- **Framing:** Starts with a deliberately simple `ImageLoader`, then introduces plugins as an escape hatch and shows multiple flavors of the same pattern.
- **Claim/evidence order:** Principle first (“start simple”), then a thin concrete implementation, then new requirements that stress it, then an injected plugin protocol and implementations. The article repeatedly asks what should remain in the base type before adding flexibility.
- **Code/prose:** The most code-dense Sundell sample: 14 blocks / 130 lines against ~1.7k prose words. Code is not decorative; each block is a change to the same running example.
- **Transitions:** Four meaningful H2s—simple baseline, plugins, variations, conclusion—plus connective prose that moves from one responsibility to the next.
- **Closing:** Gives both the benefit and the cost: plugins keep a core narrow but can fragment a system and make debugging harder. The ending is a conditional judgment and a reader question, not a universal prescription.
- **Length/headings:** ~2.1k words including code; longer than S1/S2 and correspondingly more scaffolded.
- **Deliberately absent:** No claim that plugin architecture is inherently modern or superior, no performance data, and no fictional user success story.

#### S4 — Making async system APIs backward compatible

- **Opening:** Opens on a concrete deployment mismatch: Swift concurrency is back-deployable, but an async `URLSession` API still produces an availability compiler error.
- **Framing:** A single focused bridge: retrofit the API with a checked throwing continuation and add a deprecation annotation.
- **Claim/evidence order:** Compiler failure → minimal compatibility code → the corrected use case → precise boundaries. Sundell explicitly says the sample does not handle cancellation and names when automatic compatibility already exists.
- **Code/prose:** 2 blocks / 25 lines against ~351 prose words. Each block is preceded by the problem it resolves and followed by the exact limitation or consequence.
- **Transitions:** No internal H2; the page relies on short paragraphs and the compiler-error/code/result sequence.
- **Closing:** Ends with a caveat about which APIs need this treatment and links to the deeper continuation article; there is no “Conclusion” heading.
- **Length/headings:** A ~470-word focused note, intentionally too short for a tutorial scaffold.
- **Deliberately absent:** No exhaustive compatibility matrix, no full cancellation implementation, and no broad history of Swift concurrency.

#### S5 — Swift’s new concurrency system gains backward compatibility in Xcode 13.2

- **Opening:** States the release fact and supported OS versions in the first sentence.
- **Framing:** A release note, not a tutorial: it announces the back-deployment change and points to Apple’s release notes and developer portal.
- **Claim/evidence order:** Product fact → why it expands the audience → authoritative external links → a forward-looking note about future coverage on the site. There is no worked proof or code.
- **Code/prose:** 0 blocks and ~154 words; no code-to-prose ratio to optimize.
- **Transitions:** None beyond paragraph breaks; the short format is the structure.
- **Closing:** Closes with the site’s editorial plan—more concurrency coverage—and a resource pointer rather than a motivational call to action.
- **Length/headings:** The shortest source in the Sundell set; no internal H2 and no TOC.
- **Deliberately absent:** No migration steps, API examples, opinionated comparison, or claim that the release solves every deployment issue.

#### S6 — What role do Tasks play within Swift’s concurrency system?

- **Opening:** Defines `Task` by its operational role—an asynchronous context that can call async APIs—and immediately adds encapsulation, management, and cancellation.
- **Framing:** Four stages: bridge synchronous UI code, retain/cancel a task, understand inherited context, and await a detached result.
- **Claim/evidence order:** A UIKit `ProfileViewController` establishes the baseline. The article then adds a task reference, exposes the MainActor context trap with synchronous database work, corrects it with `Task.detached`, and finally composes the detached result with a second async call.
- **Code/prose:** 5 blocks / 135 lines against ~1.2k prose words. The code evolves one example rather than presenting unrelated snippets; prose explains the surprising behavior before the correction.
- **Transitions:** H2 headings name the conceptual shift; “however,” “at first glance,” and “in general” mark exceptions and the recommended default.
- **Closing:** Restates the three verbs—encapsulate, observe, control—and makes gradual adoption the practical consequence; it then invites questions and says thanks.
- **Length/headings:** ~1.6k words including code; 4 substantive H2s plus conclusion.
- **Deliberately absent:** No detached-task evangelism, no performance benchmark, and no formal API reference independent of the running example.

#### S7 — Creating Combine-compatible versions of async/await-based APIs

- **Opening:** Starts from maintenance reality: different frameworks need bridges that respect each framework’s conventions.
- **Framing:** Two reusable adapters, one for a single async result (`Future`) and one for an async sequence (`PassthroughSubject`).
- **Claim/evidence order:** General problem → generic abstraction → concrete `ModelLoader` use. Sundell explains why one API is a convenience initializer, why the other is a factory method, and why type erasure closes the subject’s write surface.
- **Code/prose:** 6 blocks / 59 lines against ~1.15k prose words; code is short and surrounded by API-design reasoning.
- **Transitions:** Two clear H2s and a conclusion; “rather than rushing into” marks the move from one-off code to reusable abstraction.
- **Closing:** Argues for coexistence rather than a forced rewrite from Combine to concurrency, then offers feedback/contact links.
- **Length/headings:** ~1.3k words including code; the section count matches the two-adapter shape.
- **Deliberately absent:** No claim of complete Combine parity, no benchmark, and no detailed discussion of cancellation or backpressure.

#### S8 — Why does Swift by Sundell not use any client-side JavaScript?

- **Opening:** Uses a broad historical observation about the web, then turns it into a concrete cost frame: dynamism, slowness, and tracking.
- **Framing:** A personal engineering challenge about a real site, not a language attack. “Back to basics” describes the experiment; “I don’t hate JavaScript” narrows the thesis and prevents a false universal rule.
- **Claim/evidence order:** Web tradeoff → personal design question → implementation findings → exceptions → conditional advice. The evidence is the author’s build and stated goals, not a performance study.
- **Code/prose:** 0 code blocks and ~1.5k prose words; the article explains technical decisions in prose because the subject is architecture and tradeoffs rather than an API recipe.
- **Transitions:** Narrative paragraphs and two semantic H2s carry the movement from history to challenge to boundary.
- **Closing:** Advises readers to choose tools based on product goals, explicitly permits JavaScript where appropriate, and links the open-source generator.
- **Length/headings:** ~1.5k words with only 2 H2s; prose rhythm does the structural work.
- **Deliberately absent:** No anti-JavaScript slogan, no invented universal speed claim, no benchmark, and no list of generic web rules.

### van der Lee / SwiftLee

#### V1 — Swift 6: What’s New and How to Migrate

- **Opening:** Announces the release, names migration as intimidating, and establishes first-person authority through the author’s experience migrating a 20+ package SDK.
- **Framing:** A high-scan guide: the idea behind Swift 6 → goals → what is new → incremental migration → FAQ. The page exposes an “In this article” TOC before the body.
- **Claim/evidence order:** Background and goals precede feature claims; external Swift roadmap links, own migration experience, code snippets, build-setting instructions, and FAQ answers support successive sections. It deliberately says the release has fewer “fancy” features before explaining the practical concurrency change.
- **Code/prose:** 8 code blocks, mostly small configuration/API examples, inside a 2,185-word / 9-minute article. Code appears after the feature or migration step is named and is followed by direct operational advice.
- **Transitions:** H2/H3 headings, numbered migration steps, “before diving in,” and the FAQ make the page independently skimmable. The step sequence is stronger than narrative transitions.
- **Closing:** Recaps incremental migration and compile-time safety, links to the Swift category/contact/Twitter, then the site’s author and course furniture follows.
- **Length/headings:** Longest SwiftLee source here; dense H2/H3 scaffold and FAQ are proportional to the scope.
- **Deliberately absent:** No exhaustive proposal-by-proposal catalog; the author says not all Swift 6 features matter to regular app development. No controlled migration-time data is supplied.

#### V2 — How to Use URLSession with Async/Await for Network Requests in Swift

- **Opening:** States what `URLSession` can do and immediately explains that many apps can avoid a third-party framework such as Alamofire.
- **Framing:** A linear how-to: GET request → query parameters → POST body → JSON decoding → error handling. The TOC mirrors those sections.
- **Claim/evidence order:** Each API claim is followed by a code sample and a plain-language behavior note. The article calls out a non-obvious fact—HTTP 404 does not necessarily throw—before adding explicit status validation and typed error mapping.
- **Code/prose:** 8 code blocks / 97 lines against a 637-word site count and 5-minute read time; the short prose paragraphs exist to introduce and interpret each snippet.
- **Transitions:** H2/H3 headings, “above example,” “secondly,” and “so far” make the progression explicit. A newsletter/course insertion interrupts the middle of the page but not the technical sequence.
- **Closing:** Recommends a reusable networking SDK, links to related concurrency articles, and ends with category/contact/thanks furniture.
- **Length/headings:** Compact but heavily sectioned; the page is optimized for a reader who wants to jump to one request shape.
- **Deliberately absent:** No full networking architecture, retry/cancellation strategy, test harness, or performance comparison; `httpbin.org` keeps examples concrete without pretending to be production infrastructure.

#### V3 — Enum explained in-depth with code examples in Swift

- **Opening:** Defines enums as a type-safe group of related values and promises a detailed tour of named capabilities.
- **Framing:** Reference-guide coverage: definition → raw values → `CaseIterable` → equality and associated values → `if case`/`guard case` → `fallthrough` → SwiftUI `ForEach` → `OptionSet`.
- **Claim/evidence order:** Concept definition → small code sample → explanation of compiler/readability consequence, repeated for each capability. The running `OnboardingPage` example makes later features cumulative; failures such as non-Equatable associated values are shown before the fix.
- **Code/prose:** 24 blocks / 177 lines against a 1,220-word / 6-minute page. Code is frequent and small; prose explains what each snippet demonstrates instead of leaving examples unlabeled.
- **Transitions:** A TOC and H2/H3 headings provide the map; “as you can see,” “however,” and “in this case” connect one language feature to the next.
- **Closing:** Summarizes compile-time safety and the main enum capabilities, then directs readers to more Swift articles and the category page.
- **Length/headings:** Dense heading and code rhythm is appropriate for a reference/deep-dive page.
- **Deliberately absent:** No formal language-semantics account, benchmark, or exercise set; the article stays at approachable application examples.

#### V4 — Universal Links implementation on iOS

- **Opening:** Starts with the user experience of opening content in an app, gives WeTransfer as a concrete example, and defines the purpose before implementation.
- **Framing:** Difference between deeplinks and Universal Links → associated-domain file → app entitlement/subdomains → in-app handling → testing.
- **Claim/evidence order:** Definition and URL comparison precede the AASA JSON, which precedes Xcode configuration and app handling. A Stock Analyzer example and screenshots make the abstract association concrete.
- **Code/prose:** 3 code blocks / 47 lines against a 980-word / 5-minute page. The JSON appears only after the file’s job and security relationship are explained.
- **Transitions:** TOC, H2/H3 headings, “before we dive in,” screenshots, and “lastly” make a multi-system setup navigable.
- **Closing:** Gives a compact implementation recap, then offers related category/contact links and thanks.
- **Length/headings:** Medium how-to with four major waypoints and several substeps.
- **Deliberately absent:** No complete sample app or exhaustive Universal Link edge-case matrix; testing is described operationally but not measured.

#### V5 — SwiftUI Button: Custom Styles, Variants, and Best Practices

- **Opening:** Names the range of built-in/custom styles and leads with an actionable accessibility rule: prefer `Button` over tap gestures when possible.
- **Framing:** Basic button → image/roles → system styles → reusable custom `ButtonStyle` → `PrimitiveButtonStyle` for custom interaction.
- **Claim/evidence order:** Each capability gets a minimal code sample, an explanation of the result, and then a more powerful variant. The article explicitly pairs more control with more responsibility when it reaches primitive styles.
- **Code/prose:** 14 blocks / 97 lines against an 855-word / 5-minute page; snippets are short and visual, with an image and repeated API examples.
- **Transitions:** TOC, H2/H3 headings, “however,” “finally,” and “in some cases” distinguish the default, reusable, and exceptional paths.
- **Closing:** Summarizes the customization range and links to related SwiftUI elements/category/contact; “Thanks!” follows.
- **Length/headings:** Medium feature tutorial with dense code-to-prose alternation.
- **Deliberately absent:** No design-system benchmark, accessibility test data, or claim that custom styles should replace standard controls everywhere.

#### V6 — The 7 changes I do for every new Xcode project

- **Opening:** First-person habit plus a concrete risk: even new projects still default to Swift 5, so fundamentals may need refactoring later.
- **Framing:** A page-wide numbered list after a short “new vs. existing” section: approachable concurrency, upcoming features, Swift 6, targets, build settings, app groups, and folder structure.
- **Claim/evidence order:** Each change states the recommendation, gives a reason from practice or migration pain, and links to a video/article where relevant. The article uses no code blocks; settings names and screenshots carry the operational detail.
- **Code/prose:** 0 code blocks; ~1,077 words / 4 minutes. This is a practice checklist rather than a code tutorial.
- **Transitions:** The TOC and numbered H2s do nearly all the navigation work; prose between items is intentionally short and independent.
- **Closing:** Reframes the seven changes as a habit and hopes they help readers make better projects, then says thanks. Course/author furniture follows outside the technical close.
- **Length/headings:** Eight H2s for a 4-minute list is deliberate scanability, not narrative depth.
- **Deliberately absent:** No alternative seven-item set, measured debt reduction, or claim that every project/team should apply all seven unchanged.

#### V7 — Battery life on iOS and the myth of killing apps

- **Opening:** Personal scene (the author’s wife kills apps) plus a viral “close all apps” button turns a common habit into a testable myth.
- **Framing:** Lifecycle states → OS memory/usage optimization → consequences of manual killing → how to inspect launches → engineer responsibility.
- **Claim/evidence order:** Explains lifecycle first, then gives OS-level reasoning and personal app experience; only afterward gives a low-cost measurement path in Xcode’s Debug Navigator. It includes a useful scope qualifier: impact varies by app and launch optimization.
- **Code/prose:** 0 code blocks; 917 words / 4 minutes. The evidence is a lifecycle model, an anecdote, and tool instructions rather than executable code.
- **Transitions:** H2/H3 headings and a short numbered sequence for the Debug Navigator keep the myth explanation easy to scan.
- **Closing:** Ends with a practical clarification—do not make killing apps a habit—and a personal note about sharing the video, followed by thanks.
- **Length/headings:** Short explanatory note with five major sections and five small state/detail subsections.
- **Deliberately absent:** No controlled battery experiment, detailed Power Profiler tutorial, or universal energy number; the article tells readers where to measure their own app.

#### V8 — Parameterized tests in Swift: Reducing boilerplate code

- **Opening:** Defines the benefit in one sentence and tells readers to read the basic Swift Testing article first because this is an advanced feature.
- **Framing:** Definition → repeated individual tests → grouped loop → parameterized test → multiple argument collections and `zip`.
- **Claim/evidence order:** Shows the same feature-domain test in progressively less repetitive forms. A simulated failing argument and Test Navigator screenshot make the diagnostic benefit visible before the second argument-collection case.
- **Code/prose:** 7 blocks / 62 lines against a 663-word / 4-minute page; the code is a sequence of transformations, not disconnected recipes.
- **Transitions:** TOC, two H2s, “as you can see,” and the failure scenario mark each improvement.
- **Closing:** Summarizes both reduced maintenance and per-argument failure visibility, then points to more Swift Testing articles and says thanks.
- **Length/headings:** Compact tutorial with a small number of headings because the code progression provides most of the structure.
- **Deliberately absent:** No test-performance benchmark or general test-design theory; the article stays with one illustrative domain.

### relux.works target level

#### R1 — How We Made Our Site Agent-Native, Without Cutting Corners

- **Opening:** Places an agent in a founder’s site-discovery scenario, asks whether the agent can actually do business, and gives a before/after scanner score (29 to 100) immediately.
- **Framing:** A chronological case study with an explicit ethical/operational rule first, followed by score-labeled steps: hygiene, real gateway, discovery, last mile, score interpretation, intentional red checks, and takeaways.
- **Claim/evidence order:** Baseline score → architecture/endpoint changes → an end-to-end inquiry test → scanner limitations and index observations → explicit refusals. The score is not treated as proof of reach; the article checks what infrastructure really answers.
- **Code/prose:** No fenced code; endpoints, protocol names, a table, and lists carry the technical detail inside ~1.3k words. The lack of code is deliberate because the proof is operational behavior, not a snippet.
- **Transitions:** Step headings encode score deltas; the recurring “real thing vs. static metadata” rule links sections.
- **Closing:** “What we leave red on purpose,” six takeaways, and a real agent gateway CTA. The close preserves the refusal boundary instead of ending in generic AI optimism.
- **Length/headings:** Eight H2 sections, moderate length, high information density.
- **Deliberately absent:** No claim that a readiness score controls search ranking; no fake endpoint or unsupported commerce protocol; no generic “AI is the future” conclusion.

#### R2 — From AI Concept to Production Identity: When AI Should Write SVG

- **Opening:** Shows the finished identity family, then states the production thesis: generated pixels can set direction, but production requires geometry, controlled decisions, and independent proof. Four lessons and shipped deliverables follow before the first H2.
- **Framing:** A project narrative organized around representation choice, critique protocol, direct SVG construction, reconstruction versus tracing, Inkscape, native-size judgment, layered validation, shipped system, and a reusable eight-step pipeline.
- **Claim/evidence order:** Requirements and uncertainty → model outputs and diagnosis → measured geometry hypotheses → source code/commands → controlled render comparisons → independent file checks → shipped result. It distinguishes fixed intent from hypotheses and names authority limits.
- **Code/prose:** 5 fenced code blocks amid ~2.3k words, plus 5 images. Code is introduced as a build contract or production command and followed by what it proves; it is never presented as self-validating.
- **Transitions:** Stage headings and repeated vocabulary—representation, geometry, reconstruction, proof—make a long case study coherent. Lists compress lessons only after the narrative has earned them.
- **Closing:** Converts the project into an eight-step reusable pipeline, then gives a tightly scoped service CTA. The method ships with the files rather than a motivational flourish.
- **Length/headings:** Longest relux sample; 9 H2s, visual evidence, code, and QA are proportionate to the number of stages.
- **Deliberately absent:** No claim that AI autonomously designed a production-ready logo, no visual-similarity-only acceptance, and no unexplained “final” without native-size or independent checks.

#### R3 — A Semantic Core Instead of a Phrasebook

- **Opening:** Identifies two audiences and the cost of mixing runtime rules with evaluation metadata, then grounds the distinction in an unsuccessful Caveman PR and a correction to the article’s own earlier overclaim.
- **Framing:** Runtime/evaluation boundary → ID assignment → taxonomy structure → evidence completeness → runner isolation → related runtime example → supported claim → practical sequence.
- **Claim/evidence order:** Incident and correction → plain-language rule table → JSON examples → concrete PR/gate behavior → explicit limits on what the evidence proves → nine-step operational sequence.
- **Code/prose:** 3 fenced code blocks plus tables in ~1.3k words. JSON and command-oriented examples are introduced as evidence for a boundary, not as a code dump.
- **Transitions:** Semantic H2s move from conceptual distinction to implementation controls. The author repeatedly narrows claims when the evidence does not support a wider one.
- **Closing:** A nine-step sequence followed by the boundary principle—put information where it is consumed. It explicitly refuses to claim semantic equivalence or token savings not measured.
- **Length/headings:** Eight H2s; moderate length with high evidence density.
- **Deliberately absent:** No claim that an open PR is a merged product result, no copied raw corpus, and no causal claim from taxonomy IDs to model quality.

#### R4 — Do Short Field Names Actually Save Agent Tokens?

- **Opening:** Names a tempting optimization, gives the alias examples, and states the measured no-go result early: five-token saving versus an 85-token dictionary cost in the modeled compact format.
- **Framing:** Three studies—raw token savings, comprehension, session economics—followed by batching, representation analysis, a decision table, and a replacement optimization order.
- **Claim/evidence order:** Hypothesis → fixed-seed synthetic counts → controlled comprehension benchmark → explicitly labeled session simulation → batching comparison → external supporting literature with scope caveat → thresholded decision.
- **Code/prose:** 6 fenced blocks, tables, and ~1.8k words. The examples make format differences inspectable; tables carry repeated numeric evidence more efficiently than prose.
- **Transitions:** Study headings and subheadings provide the map; “the result,” “that does not make,” and “the lesson” convert data into a bounded engineering decision.
- **Closing:** Gives a five-step optimization order and a general lesson—optimize repeated structure before compressing meaning—without claiming universal tokenizer economics.
- **Length/headings:** Ten H2/H3 waypoints, appropriate for a measured research note with multiple conditions.
- **Deliberately absent:** No claim that aliases are always bad, no unqualified universal token count, and no hidden assumption that simulated eviction rates are production observations.

## Candidate behavioral invariants

The following candidates are plain-language rules. Every item has at least two
primary-page citations. The verdict is about the extraction criterion: whether
following the rule would visibly change what a writer produces, not whether the
rule is aesthetically attractive.

### Recommended for the first `CORE.md` slice

1. **Open on a concrete problem, tension, decision, or surprising observation.**
   Sundell starts S1 from the familiar GCD call and its hidden depth, and S2
   from the false-positive testing problem; SwiftLee starts V2 from what
   `URLSession` enables and V7 from a real app-closing habit; relux starts R1
   from an agent trying to transact and R4 from a measured optimization
   temptation. ([S1](https://www.swiftbysundell.com/articles/a-deep-dive-into-grand-central-dispatch-in-swift/), [S2](https://www.swiftbysundell.com/articles/unit-testing-asynchronous-swift-code/), [V2](https://www.avanderlee.com/concurrency/urlsession-async-await-network-requests-in-swift/), [V7](https://www.avanderlee.com/optimization/battery-life-on-ios-and-the-myth-of-killing-apps/), [R1](https://relux.works/en/blog/agent-ready-website/), [R4](https://relux.works/en/blog/field-name-alias-token-study/))
   **Verdict: text-changing; enter the core.** This rules out “In this post I
   will explain…” as the default first move and forces the draft to choose an
   anchor a reader can recognize.

2. **Name the bounded question and the article’s scope before expanding into background.**
   S4 states the availability mismatch before the continuation fix; S7 names
   the compatibility problem before designing two adapters; V1 tells the
   reader that migration, not novelty alone, is the problem; V4 defines the
   user-facing Universal Link outcome before configuration; R3 and R4 state
   their boundary/decision before presenting the evidence. ([S4](https://www.swiftbysundell.com/articles/making-async-system-apis-backward-compatible/), [S7](https://www.swiftbysundell.com/articles/creating-combine-compatible-versions-of-async-await-apis/), [V1](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/), [V4](https://www.avanderlee.com/swiftui/universal-links-ios/), [R3](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/), [R4](https://relux.works/en/blog/field-name-alias-token-study/))
   **Verdict: text-changing; enter the core.** It makes the first paragraphs
   state what is being solved and what is deliberately outside scope.

3. **Use a running concrete example, and introduce each code sample after the prose has named the situation and expected behavior.**
   S2 uses one asynchronous test to expose a false positive before fixing it;
   S3 evolves one `ImageLoader`; S6 evolves one view controller; V8 shows the
   same test as separate methods, a loop, and a parameterized test; R2 turns
   design requirements into measured SVG and build commands. ([S2](https://www.swiftbysundell.com/articles/unit-testing-asynchronous-swift-code/), [S3](https://www.swiftbysundell.com/articles/making-swift-code-extensible-through-plugins/), [S6](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/), [V8](https://www.avanderlee.com/swift-testing/parameterized-tests-reducing-boilerplate-code/), [R2](https://relux.works/en/blog/when-ai-should-write-svg/))
   **Verdict: text-changing; enter the core.** A code dump becomes a sequence
   of evidence-bearing examples with a visible reason for every block.

4. **Order technical explanation from a simple or familiar baseline through the useful improvement, then the edge case or alternative.**
   S1 moves from common dispatch to work items, groups, semaphores, and file
   sources; S6 moves from ordinary `Task` to cancellation, inherited context,
   and detached work; V3 moves from defining an enum to raw values, iteration,
   associated values, and pattern matching; V5 moves from default buttons to
   custom interaction; R2 moves from raster direction to production SVG and
   QA. ([S1](https://www.swiftbysundell.com/articles/a-deep-dive-into-grand-central-dispatch-in-swift/), [S6](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/), [V3](https://www.avanderlee.com/swift/enumerations/), [V5](https://www.avanderlee.com/swiftui/swiftui-button-styles/), [R2](https://relux.works/en/blog/when-ai-should-write-svg/))
   **Verdict: text-changing; enter the core.** It prevents a feature list from
   becoming a random catalog and gives readers a reason to keep moving.

5. **Put claims next to the evidence that earns them, and name the evidence type.**
   Sundell S2 ties its testing recommendation to a demonstrated false positive;
   S4 ties the bridge to the compiler error and then names the missing
   cancellation behavior; V1 combines Swift roadmap links, migration experience,
   and configuration examples without treating them as the same kind of proof;
   R4 labels fixed-seed measurements, controlled comprehension results, and
   simulated session economics separately; R3 distinguishes gate execution from
   semantic equivalence. ([S2](https://www.swiftbysundell.com/articles/unit-testing-asynchronous-swift-code/), [S4](https://www.swiftbysundell.com/articles/making-async-system-apis-backward-compatible/), [V1](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/), [R3](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/), [R4](https://relux.works/en/blog/field-name-alias-token-study/))
   **Verdict: text-changing; enter the core.** It changes unsupported assertion
   paragraphs into claim → evidence → interpretation, and prevents a number or
   personal anecdote from impersonating a controlled result.

6. **State tradeoffs, failure modes, and refusal boundaries instead of presenting the technique as universally right.**
   S3 names plugin fragmentation and debugging cost; S6 limits detached tasks
   to cases needing a new context; S8 says JavaScript can still be appropriate;
   V2 calls out status-code handling; V5 pairs control with responsibility; V7
   says battery impact varies by app; R1 leaves unsupported protocols red and R3
   refuses claims the evidence cannot establish. ([S3](https://www.swiftbysundell.com/articles/making-swift-code-extensible-through-plugins/), [S6](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/), [S8](https://www.swiftbysundell.com/special/javascript-free/), [V2](https://www.avanderlee.com/concurrency/urlsession-async-await-network-requests-in-swift/), [V5](https://www.avanderlee.com/swiftui/swiftui-button-styles/), [V7](https://www.avanderlee.com/optimization/battery-life-on-ios-and-the-myth-of-killing-apps/), [R1](https://relux.works/en/blog/agent-ready-website/), [R3](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/))
   **Verdict: text-changing; enter the core.** The draft must include at least
   one “when not to use / what this does not prove” boundary where the subject
   has a meaningful failure mode.

7. **Use headings as semantic waypoints whose density follows the article’s shape and length; do not add a generic template skeleton by reflex.**
   S1, S2, S6, and S7 use headings named for APIs or conceptual moves; S4 and
   S5 are short enough to have no internal H2; S8 uses only two narrative
   waypoints. SwiftLee V1/V3/V4 use dense H2/H3 navigation for broad guides,
   while R2/R4 use stage/study headings for multi-part evidence. ([S1](https://www.swiftbysundell.com/articles/a-deep-dive-into-grand-central-dispatch-in-swift/), [S4](https://www.swiftbysundell.com/articles/making-async-system-apis-backward-compatible/), [S5](https://www.swiftbysundell.com/special/swift-concurrency-backward-compatibility/), [S8](https://www.swiftbysundell.com/special/javascript-free/), [V1](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/), [V3](https://www.avanderlee.com/swift/enumerations/), [R2](https://relux.works/en/blog/when-ai-should-write-svg/), [R4](https://relux.works/en/blog/field-name-alias-token-study/))
   **Verdict: text-changing; enter the core as a conditional rule.** It changes
   the number and names of section breaks: short focused notes stay prose-led,
   while long guides expose their actual conceptual map.

8. **Close on a useful consequence, decision, warning, or next action; do not end with an empty recap or motivational fog.**
   S2 closes with the actionable warning against `sleep`; S6 with gradual
   adoption; S7 with coexistence rather than forced rewrite; V2 with a reusable
   networking-layer consequence; V8 with diagnostic and maintenance benefits;
   R1 with working-infrastructure takeaways and intentional red checks; R4 with
   an evidence-backed optimization order. ([S2](https://www.swiftbysundell.com/articles/unit-testing-asynchronous-swift-code/), [S6](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/), [S7](https://www.swiftbysundell.com/articles/creating-combine-compatible-versions-of-async-await-apis/), [V2](https://www.avanderlee.com/concurrency/urlsession-async-await-network-requests-in-swift/), [V8](https://www.avanderlee.com/swift-testing/parameterized-tests-reducing-boilerplate-code/), [R1](https://relux.works/en/blog/agent-ready-website/), [R4](https://relux.works/en/blog/field-name-alias-token-study/))
   **Verdict: text-changing; enter the core.** The final paragraph must do
   work—tell the reader what follows, what to avoid, or what decision the
   evidence supports.

### Candidates to keep conditional or out of the first core

9. **Use first person for lived engineering experience and second person for a reader’s action, while keeping technical claims impersonal only when evidence warrants it.**
   This is visible in Sundell S8’s personal site challenge and S3’s conditional
   “whether or not” judgment, SwiftLee V1’s migration experience and V7’s
   personal observation, and relux R1/R2’s collective project voice. ([S8](https://www.swiftbysundell.com/special/javascript-free/), [S3](https://www.swiftbysundell.com/articles/making-swift-code-extensible-through-plugins/), [V1](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/), [V7](https://www.avanderlee.com/optimization/battery-life-on-ios-and-the-myth-of-killing-apps/), [R1](https://relux.works/en/blog/agent-ready-website/), [R2](https://relux.works/en/blog/when-ai-should-write-svg/))
   **Verdict: text-changing, but conditional.** It changes pronoun choice and
   authority framing, but the core should permit an individual, team, or
   maintainer voice rather than force “I” or “you” in every paragraph.

10. **Use a numbered/list scaffold only when the article is genuinely procedural, comparative, or data-oriented; let a short essay or deep dive remain prose-led.**
    SwiftLee V6 is deliberately a seven-change checklist; V1 uses numbered
    migration steps; R2 uses a final eight-step reusable pipeline and R4 uses
    study/result tables. In contrast, Sundell S5 is a 154-word release note with
    no headings, S8 is a prose argument, and R3’s nine-step sequence comes only
    after the evidence. ([V6](https://www.avanderlee.com/xcode/the-7-changes-i-do-for-every-new-xcode-project/), [V1](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/), [R2](https://relux.works/en/blog/when-ai-should-write-svg/), [R4](https://relux.works/en/blog/field-name-alias-token-study/), [S5](https://www.swiftbysundell.com/special/swift-concurrency-backward-compatibility/), [S8](https://www.swiftbysundell.com/special/javascript-free/), [R3](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/))
    **Verdict: text-changing, but conditional.** The first core should encode
    the genre bound, not ban lists or force them everywhere.

11. **Prefer one reusable vocabulary or decision lens over unrelated tips.**
    Sundell S3 keeps returning to scope and extensibility, S6 to task context
    and cancellation; SwiftLee V1 keeps returning to incremental migration and
    V5 to the control/responsibility tradeoff; R2 uses representation/geometry/
    proof and R4 uses repeated structure before field-name compression. ([S3](https://www.swiftbysundell.com/articles/making-swift-code-extensible-through-plugins/), [S6](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/), [V1](https://www.avanderlee.com/concurrency/swift-6-migrating-xcode-projects-packages/), [V5](https://www.avanderlee.com/swiftui/swiftui-button-styles/), [R2](https://relux.works/en/blog/when-ai-should-write-svg/), [R4](https://relux.works/en/blog/field-name-alias-token-study/))
    **Verdict: text-changing, but defer as a separately named core rule.** It is
    a useful editorial test for coherence, but it overlaps with the stronger
    baseline-to-edge and claim-to-evidence rules above.

The recommended first slice is therefore candidates 1–8, with 9–11 available
as conditional guidance during core drafting. The core should stay small: the
goal is not to encode every page feature, CTA, or preferred pronoun.

## Anti-patterns and neuroslop markers

These are failure modes to guard against, not universal prohibitions. The
corpus contains controlled examples of several forms, which is why the
counterexample column matters. A single “let’s dive in” or a single list is not
neuroslop; the marker is the repeated form when it substitutes for reasoning.

| Marker / anti-pattern | What the corpus shows | Concrete counterexample and implication |
| --- | --- | --- |
| **Hedging clusters** | Strong pages use precise, local qualifiers for real uncertainty, not a pile of “might/could/perhaps/in many cases” around every claim. | S4 says its continuation sample does **not** handle cancellation and names a fuller implementation; V7 says the battery effect varies by app; R4 labels session eviction figures as simulation assumptions. One scoped caveat earns trust; a cluster of generic hedges should be cut. |
| **Empty summaries** | Conclusions usually compress the operational consequence rather than repeat the title. | S2 ends with the concrete warning to avoid `sleep`; V8 says parameterized tests expose the argument that failed; R4 gives a five-step optimization order. A closing that only says “we covered X and Y” would remove the useful decision. |
| **Listicle scaffolding applied to every genre** | Lists are effective for procedures and measured studies but not a default for a short note or argument. | S5 has 154 words and no H2; S8 carries a 1.5k-word tradeoff argument with two narrative headings; R3 delays its nine-step list until after evidence. Use the list when it represents the source structure, not to manufacture one. |
| **Motivational closers** | Technical closes are usually a decision, warning, or next action; generic encouragement is secondary site furniture at most. | S7 argues that teams need not rewrite Combine code; V7 asks readers to stop killing apps as a habit; R1 keeps unsupported protocols red. “Keep building, stay curious, and great things will happen” would add no technical consequence. |
| **Uniform paragraph rhythm** | The writers vary prose, code, tables, screenshots, examples, and short/long paragraphs according to the claim. | S2 alternates failed test → fixed test → explanation; V8 shows three versions of the same test plus failure visibility; R2 alternates geometry prose, measurements, commands, renders, and QA. A sequence of same-sized claim paragraphs without evidence is a warning. |
| **Over-signposting** | SwiftLee uses a useful TOC and Sundell uses semantic H2s, but neither needs a label for every transition. | S1 has no upfront TOC and still moves clearly through named APIs; S4 and S5 have no internal H2 because their short sequences are self-evident; R3’s headings are meaningful, not “Step 1: Introduction to the Introduction.” Preserve navigation where scale requires it, remove scaffolding that repeats the paragraph. |
| **Unearned superlatives** | Casual enthusiasm occurs, but the strongest pages attach importance to a visible behavior, measurement, or constraint. | SwiftLee V3 says “The best of all” around `CaseIterable`, and V2 promises a “robust networking layer” without a production benchmark; Sundell S1 says “Imagine all the cool developer tools.” Against that, R4 gives thresholds and measured ranges, R2 gives native-size proof, and R1 explains what its “perfect 100” does not measure. Replace unsupported “best/ultimate/robust/perfect” with the property and evidence. |
| **Generic preamble / “in this article” throat-clearing** | Both writers sometimes provide a contents map, but the article itself normally starts with the problem or use case. | S2, V2, V4, R1, and R4 all get to a concrete problem immediately; V1’s TOC is navigation after the page chrome, not a substitute for the opening claim. A paragraph announcing that the article will be “clear, comprehensive, and practical” should be replaced by the actual problem. |
| **Metric theater / false precision** | Numbers are useful when their source, model, and limits are visible; they are not proof merely because they are exact. | R4 names tokenizer, seed, query mix, and simulation assumptions; R3 distinguishes tested gate execution from model equivalence; R1 separates scanner readiness from reach. Do not copy exact-looking percentages without the measurement boundary. |
| **Code as decoration** | Every useful code block answers a question or demonstrates a changed behavior. | S3’s `ImageLoader` evolves as requirements grow; V8’s code changes show why parameterization helps; R2’s SVG commands are tied to geometry and build proof. A snippet with no stated input, output, or implication is a cut candidate. |

## Sundell versus van der Lee

### Shared behavioral floor

Both writers repeatedly open with a problem or use case, explain through small
concrete examples, move from a familiar baseline toward a more capable or
exceptional form, use headings that name the actual concept, and close with a
practical consequence plus related resources. Both also use first-person
experience when it is relevant and qualify edge cases rather than pretending
that an API has no costs. R1–R4 show the target level can preserve this floor
while adding measured evidence and explicit refusal boundaries.

### The meaningful differences

| Dimension | Sundell | van der Lee / SwiftLee | Bound for `developer-writer` |
| --- | --- | --- | --- |
| Opening register | Prose-led problem or conceptual surprise; even deep dives often start with two paragraphs and then a named H2. | More often combines a direct definition, reader promise, personal authority, and a visible TOC. | Require a concrete anchor; allow either a compact argument opener or a skimmable guide opener. |
| Structural density | Headings scale down sharply for short pieces. S4/S5 have no internal H2; S8 uses two H2s for a long prose note. | H2/H3 and TOC density is high even for 4–5 minute pages; headings make each search-intent unit addressable. | Use semantic waypoints, but make density proportional to actual conceptual branches rather than site template. |
| Code role | Compact, explanatory, often one running example that is refactored across sections. Comments and surrounding prose explain the surprising behavior. | More numerous small snippets, often one per API variant, paired with screenshots, links, and “how to configure” steps. | Introduce code after a named situation; prefer a running example for deep dives and separate snippets only when variants are truly independent. |
| Evidence style | The behavior of the code and the author’s reasoning are the main evidence; caveats are often embedded immediately after the example. | Mixes code with author experience, external references, screenshots, video links, and product examples; the page is optimized for learning and retrieval. | Name whether a statement is demonstrated by code, measured, externally sourced, or experiential. Do not let SEO or product furniture stand in for evidence. |
| Tradeoff language | Especially explicit about “not always appropriate,” cancellation, context inheritance, and scope; S8 spends a whole section separating a decision from hostility to a tool. | Also includes tradeoffs, but practice lists and feature guides sometimes rely more on recommendation language and personal authority. | Keep the Sundell-level boundary discipline as the hard floor. |
| Close | Often a direct recommendation/question followed by “Thanks for reading!” and related links; short release note S5 simply points forward. | Usually a recap, related-article list/category link, “Thanks!”, and persistent author/product/course furniture. | Require a consequence or decision before any CTA or generic thanks. |
| Genre spread | Strong at deep dives, architecture notes, and focused compatibility explanations; short notes can be almost unscaffolded. | Strong at searchable how-to/reference pages, release/migration walkthroughs, and practical checklists. | Combine Sundell’s argument and example discipline with SwiftLee’s scanability only when the article’s scope warrants it. |

The recommendation is a bound, not a blended imitation: the first core should
take Sundell’s problem → example → consequence rhythm and van der Lee’s
reader-oriented waypoints, while refusing to encode newsletter/course CTAs,
site-specific ad placement, or a mandatory listicle/TOC template. The relux
posts are already closest to the desired hybrid: R1/R3/R4 put a decision and
its evidence in view, while R2 uses enough headings and staged artifacts to
make a long production story inspectable.

## What the writers deliberately refuse to do

Across the sources, the useful absences are as important as the visible moves:

- They do not start every page with a neutral topic announcement or generic
  promise of clarity.
- They do not treat code as self-explanatory; code follows a scenario and gets
  an interpretation.
- They do not turn every article into a page-wide numbered list. Short notes,
  opinion/practice essays, and some deep dives remain prose-led.
- They do not claim that a technique is universally right when there is a
  meaningful alternative or failure mode.
- They do not use an exact number as a substitute for its measurement design.
  R4 names the tokenizer and simulation assumptions; R1 explains what its
  scanner score cannot tell the reader.
- They do not close a technical argument with inspiration alone. Their useful
  close is a recommendation, a warning, a decision, a consequence, or a
  pointer to the next technical resource.
- They do not present an unmerged experiment or an incomplete code sample as a
  finished product. R3 corrects its own earlier overclaim; S4 labels its
  cancellation gap; R2 makes independent proof part of the deliverable.

## Limits of the evidence

1. **Sample size:** 20 posts is enough to generate candidates, not enough to
   estimate a writer’s full distribution or prove an invariant is universal.
   The writer-level samples are only 8 each, and relux has 4.

2. **Selection bias:** Posts were selected for accessibility, English language,
   dated primary pages, and the requested spread of genres. This is not a
   random sample. Highly linked, readable, and still-live pages are more likely
   to be selected than obscure or removed work.

3. **Genre skew:** The sample is heavily Swift/iOS and concurrency/UI/testing
   focused. The relux subset is unusually concentrated in AI-native systems,
   evaluation, agent-facing infrastructure, and production identity work. The
   findings should not be transferred unchanged to API reference manuals,
   academic papers, incident reports, or marketing copy.

4. **Time and template drift:** Sundell spans 2017–2022 archival pages and a
   site architecture that explicitly labels older posts as archived. SwiftLee
   spans 2024–2025 pages whose site template includes TOCs, reading times, and
   persistent course/newsletter furniture. Relux pages are 2026 work and may
   reflect a team editorial process rather than one individual voice. Dates in
   the source list are publication dates; later updates may affect current
   wording.

5. **Length measurement:** Sundell’s content is static HTML with code blocks,
   while SwiftLee exposes a structured-data word count and reading time. Relux
   counts are from Markdown. These numbers are useful for relative shape, not
   a cross-site ranking of verbosity.

6. **No reader-outcome data:** The corpus provides no controlled measure of
   comprehension, task completion, retention, search success, or reader
   engagement. “Text-changing” means an editor can point to a structural or
   evidentiary difference, not that the invariant has been proven to improve
   reader outcomes.

7. **No causal attribution:** We observe pages, not the authors’ complete
   drafting process. A repeated move may result from site templates, editing,
   publication constraints, or genre convention rather than a conscious rule
   by the writer.

8. **Evidence versus quality judgment:** The corpus shows behaviors associated
   with the selected reference writers; it does not establish that every one of
   those behaviors is necessary for strong technical writing. The core should
   therefore adopt only the candidates that visibly change output and keep the
   genre-dependent rules conditional.

## Recommendation for the consuming core

Enter candidates 1–8, in this order of runtime priority:

1. concrete tension/problem opening;
2. bounded question and scope;
3. scenario-first progressive code/evidence;
4. baseline → improvement → edge case ordering;
5. claim adjacent to named evidence;
6. explicit tradeoffs and refusal boundaries;
7. semantic headings proportional to shape;
8. consequence/decision/action close.

Treat first/second-person voice, numbered scaffolding, and a single recurring
vocabulary as conditional editorial guidance, not mandatory core rules. Keep
all taxonomy IDs, evidence matrices, source manifests, and evaluation metadata
outside the runtime core as required by the repository method. The first
production slice can now draft `CORE.md` without another serial research leaf;
remaining uncertainty belongs in evaluation and comparison, where it can be
measured against the stated limits.

## Verification record

- Primary source list: 8 Sundell + 8 SwiftLee + 4 relux.works = 20 pages.
- Every structural card records opening, framing, claim/evidence order,
  code/prose shape, transitions, closing, length/headings, and absences.
- Every candidate has at least two linked primary citations and an explicit
  text-changing verdict.
- Artifact scope: this one Markdown document; no source archive or copied
  corpus.
- Actual worker time: approximately 25 minutes from the tracked run start
  through research, writing, local verification, and packaging; within the
  90-minute budget.

## Follow-up rationale: meaningful domain references

The existing corpus supports a narrower companion rule for examples and
cross-references. Sundell introduces asynchronous tests, `ImageLoader`, and
`Task` through the situation and behavior they demonstrate before changing the
code ([S2](https://www.swiftbysundell.com/articles/unit-testing-asynchronous-swift-code/),
[S3](https://www.swiftbysundell.com/articles/making-swift-code-extensible-through-plugins/),
[S6](https://www.swiftbysundell.com/articles/the-role-tasks-play-in-swift-concurrency/)).
SwiftLee explains the job of a Universal Links file before showing its literal
JSON and pairs each API sample with its observed behavior ([V2](https://www.avanderlee.com/concurrency/urlsession-async-await-network-requests-in-swift/),
[V4](https://www.avanderlee.com/swiftui/universal-links-ios/)). The relux
case studies likewise use named endpoints, protocols, tables, commands, and
independent checks as inspectable evidence, not as unexplained labels
([R1](https://relux.works/en/blog/agent-ready-website/),
[R2](https://relux.works/en/blog/when-ai-should-write-svg/),
[R3](https://relux.works/en/blog/semantic-core-instead-of-phrasebooks/)).

**Extraction:** an example or cross-reference should identify the meaningful
domain object and the behavior or relationship the reader needs. `T-209` or
“case 3” alone does not explain a task, status, or failure. A literal code,
protocol token, trace ID, or test-case ID remains appropriate when syntax or
traceability requires it, but the prose must define its role; a test-case
reference needs an accessible explained matrix or equivalent mapping. This
changes the text by replacing cosmetic label expansion with a concrete
situation, while preserving necessary identifiers.

**Limit:** the source cards are qualitative observations from a selected
technical-writing corpus; they do not prove improved comprehension or model
quality. The repository's deterministic checks can prove runtime/eval-plane
separation and that positive/negative controls are represented, but cannot
judge whether a generated paragraph has actually made every domain reference
meaningful. That semantic claim remains an explicit evaluation bound.

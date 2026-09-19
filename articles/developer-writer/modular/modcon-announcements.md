# ModCon 2026: Open source, open cloud, open silicon

_August 18, 2026_ — [original article](https://www.modular.com/blog/modcon-announcements)

---

Adding another accelerator is easy to announce and hard to make useful. The real test is whether a developer can keep the model, APIs, and serving workflow they already have when the hardware underneath changes. At the ModCon keynote, Modular and Qualcomm described a platform intended to pass that test.

This article answers two bounded questions: what Modular and Qualcomm announced on August 18, and what each announcement means for someone choosing between source access, a managed endpoint, or a wider hardware target. It covers Mojo, Modular Cloud, the newly named accelerator targets, and the MAX ecosystem. It is not an independent benchmark or a tutorial for bringing up any of those platforms.

## The release in one view

Four and a half years ago, Modular bet that AI would not run on one kind of silicon forever. The company now says the Modular Platform is production-ready, serves billions of tokens per minute, and powers real enterprise deployments. The following are the specific announcements reported from the keynote:

- <a href="https://modular.com/blog/mojo-open-source" target="_blank" rel="noopener noreferrer"><strong>Mojo 1.0 is now fully open source</strong></a> <a href="https://modular.com/blog/mojo-open-source" target="_blank" rel="noopener noreferrer">under an Apache 2.0 license.</a>
- **Modular Cloud is publicly available**, serving flagship customers such as MiniMax.
- Modular Platform now **supports AWS Trainium,** **Google TPUs,** and <a href="https://modular.com/blog/modcon-qualcomm" target="_blank" rel="noopener noreferrer"><strong>the Qualcomm Cloud AI 100 and Qualcomm Dragonfly</strong></a> accelerators alongside CPUs and GPUs. The Qualcomm post describes the Dragonfly bring-up in more detail.
- **Native Windows support is coming to Mojo** through a collaboration with the Microsoft Windows team.
- The MAX license no longer has device-usage restrictions, and MAX will be **source-available with an open alliance program,** so the wider ecosystem can build the platform with Modular.

The practical change is a common software path across more hardware classes. The availability and performance of each target still need to be checked separately; the announcement establishes the direction and the reported integrations, not identical behavior for every workload.

## Mojo becomes an open language

Mojo reached 1.0 the previous week in <a href="https://www.modular.com/blog/modular-26-5-mojo-1-0-is-here" target="_blank" rel="noopener noreferrer">Modular's announcement</a>. Modular describes that release as a stable, production-ready foundation with a guarantee that code written against it will not break unexpectedly. The ModCon announcement extends that stability story by opening the entire language under the unrestricted Apache 2.0 license: the compiler and tooling are open source, and developers can extend the language, bring it to new platforms, and build applications on it.

That opening continues the sequence Modular describes: the Mojo standard library opened in 2024, MAX kernels opened in 2025, and the language is now open as well. The concrete next step is to visit <a href="https://mojolang.org/" target="_blank" rel="noopener noreferrer">mojolang.org</a> to learn about Mojo or contribute to it.

### Windows is a separate availability milestone

Mojo already runs on macOS and Linux. Windows developers can use it through WSL, while native Windows support is still being developed with the Microsoft Windows team. That distinction matters: open source today does not mean that every native platform is already supported.

The team frames Windows as a significant opportunity because millions of developers build there. The announcement quotes Logan Iyer, CVP of Windows Platform + Developer, describing the collaboration as a way to make Mojo available on the platform developers choose:

> "We're excited to see Mojo coming to Windows and the opportunities it creates for developers working across systems and AI. Millions of developers build on Windows every day, and we're committed to helping them access the tools and technologies they need on the platform they choose."

– Logan Iyer, CVP, Windows Platform + Developer

## Modular Cloud puts the stack behind endpoints

Modular Cloud is the managed production path for the rest of the platform. It is intended to hide the work of deploying, optimizing, and operating models across heterogeneous infrastructure while exposing Modular's inference stack to developers and enterprises.

The service is generally available at <a href="https://console.modular.com/" target="_blank" rel="noopener noreferrer">console.modular.com</a>. Shared endpoints expose popular open source models through OpenAI-compatible APIs and pay-per-token pricing. Dedicated deployments run on Modular's compute or a customer's own compute, using reserved isolated instances.

The article reports that Modular Cloud had been serving OpenRouter traffic for several months under the name ModelRun. Those endpoints have consistently ranked at or near the top of the platform for latency and throughput on production traffic. It also points to <a href="https://artificialanalysis.ai/" target="_blank" rel="noopener noreferrer">Artificial Analysis</a> as an independent benchmarking firm whose results tell the same story. Those are reported production and benchmark observations; this announcement does not supply the workload, measurement window, or raw numbers needed to reproduce them.

### MiniMax is the concrete workload example

MiniMax is described as a flagship enterprise customer running M3 on a dedicated Modular deployment at billions of tokens per minute. The workload combines a 1M-token context window, native multimodality, and MiniMax Sparse Attention (MSA), which selectively attends to relevant KV blocks so the compute required as context grows can be reduced.

The reported optimization path is specific: implement M3 natively in MAX, build and tune specialized MSA kernels, and shape the deployment around MiniMax's real traffic. The example shows what the managed service is meant to absorb, but it does not prove that the same tuning or throughput applies to another model or traffic pattern.

## Portability beyond GPUs

Modular Cloud already serves production workloads on NVIDIA and AMD GPUs. The new targets extend that baseline to custom accelerators: AWS Trainium, Google TPUs, Qualcomm Cloud AI 100 Ultra, and Qualcomm Dragonfly.

The stated promise is one set of modeling APIs, serving workflows, programming language, and core abstractions. In that model, a developer authors a model once and brings it to different hardware architectures without rebuilding the surrounding software stack. Modular also reports a more than 10x reduction in engineering effort compared with traditional hardware enablement.

That reduction is a reported engineering result, not a universal performance guarantee. The article says the additional platforms will be brought into production and made available through Modular Cloud over the coming months, so hardware access and workload fit remain part of the adoption decision.

## MAX needs an ecosystem

The underlying problem is not simply that hardware is diverse. A fast accelerator is useful only when developers can reach it without being locked to a stack written for one architecture. Modular's answer is to make MAX a common foundation: choose hardware based on performance and economics, let vendors compete on the merits of their silicon, and share the software layer across CPUs, GPUs, and other accelerators.

Modular joining Qualcomm reinforces that goal: Modular says it will continue supporting and optimizing a broad range of hardware, including hardware that competes directly with Qualcomm Technologies. Two initiatives support the broader goal:

- **Opening up MAX.** The licensing model and source access are being expanded so developers, enterprises, hardware vendors, and partners can build on the platform, extend it, and contribute back.
- **Building an alliance program.** The proposed program would include hardware vendors, model providers, cloud companies, and data-center operators. Partners would help integrate MAX, optimize it for their platforms, and shape the platform's direction.

HTEC is offered as an early example. Its engineers brought up Google TPU support on Modular Platform in a few months with only a few engineers, while Modular played a supporting role. The announcement treats that as evidence that the foundation can be extended independently. d-Matrix makes the same case from the hardware-vendor side:

> "d-Matrix's and Modular's shared commitment to heterogeneous computing is underpinned by mutual support of open standards. As we enter the era of disaggregated heterogenous compute, open standards can accelerate deployment of GPUs, CPUs, and XPUs working together to drive efficiencies at scale, and it's why our partnership is such a natural fit."

> Sid Sheth, Founder & CEO of d-Matrix

The boundary is important: a common abstraction can reduce porting work, but it does not remove hardware-specific tuning, communication costs, rollout timing, or the need to measure a real workload.

## Choose the next step by workload

If you need to inspect or extend the language, start with open source Mojo 1.0 at <a href="https://mojolang.org/" target="_blank" rel="noopener noreferrer">mojolang.org</a>. If you need a managed inference endpoint, evaluate the shared or dedicated model at <a href="https://console.modular.com/" target="_blank" rel="noopener noreferrer">console.modular.com</a>. If your organization builds hardware, models, infrastructure, or applications, the announced alliance path is the relevant route: contact Modular at <a href="mailto:alliance@modular.com" target="_blank" rel="noopener noreferrer">alliance@modular.com</a>.

The concrete decision is to test the promise that matches the constraint: inspect or extend Mojo for source access, measure a representative workload on Modular Cloud for hosted serving, or contact the alliance for hardware integration. Those choices separate source access, hosted serving, and ecosystem portability instead of treating the keynote as proof that every target is interchangeable. The <a href="https://www.modular.com/modcon" target="_blank" rel="noopener noreferrer">ModCon</a> technical talks and <a href="https://www.youtube.com/watch?v=Yvb_G2Dr0mY" target="_blank" rel="noopener noreferrer">livestream</a> provide the next level of detail for people attending in San Francisco.

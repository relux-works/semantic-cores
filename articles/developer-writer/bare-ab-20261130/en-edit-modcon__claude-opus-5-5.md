# Bringing Up LLM Inference on Qualcomm Cloud AI 100 with Mojo and MAX

Porting an LLM inference stack to a non-GPU accelerator usually forces a team to rewrite three layers for each chip: the kernels, the model code, and the serving layer. Modular reports a bring-up of GPT-2 124M and Gemma 4 31B on Qualcomm Cloud AI 100 using Mojo and MAX, and says it kept the serving layer unchanged. This write-up asks two questions. Which parts of the stack had to become chip-specific? Where did the remaining engineering cost land? It summarizes Modular's reported work. It is not an independent benchmark reproduction, and every number below is Modular's.

## The hardware makes data movement the kernel author's job

Each Cloud AI 100 SoC contains 16 Neural Signal Processors (NSPs). Each NSP has HVX vector units and HMX matrix units. Fast on-chip VTCM SRAM sits next to the compute units, and explicit DMA transfers fill it from off-chip DDR. Kernels must also convert tensors into Qualcomm's tiled `crouton` layout before computing on them.

This design means a kernel has to schedule its own data staging. A kernel that computes efficiently but stages data poorly will spend its time waiting on DDR. That is an inference from the architecture, and the optimization history below is consistent with it.

## From one matmul to GPT-2

The bring-up started with matrix-multiplication kernels, built through QAIC/LLVM and launched via Mojo's `DeviceContext`. Within weeks of the first working matmul, GPT-2 124M ran end to end. Its first measured speed was 1.6x slower than the baseline Modular cited. After kernel work and DMA/VTCM optimization, Modular reports reaching 6.7x the baseline. The post's baseline configuration and measurement conditions are not reproduced here, so treat these figures as the direction and size of Modular's own progress, not as a cross-platform comparison.

## Gemma 4 31B: a model that cannot fit on one chip

The same stack then scaled to Gemma 4 31B in under six months. Gemma's roughly 60 GB of weights cannot fit in a single SoC's 32 GB of RAM. Modular therefore serves it with tensor parallelism at `TP=4` across four SoCs, which gives 128 GB of aggregate RAM. The deployment combines:

- MXFP6 weights
- an int8 KV cache, which Modular reports causes no significant accuracy loss (no accuracy metric accompanies that claim here)
- a paged flash-attention kernel
- 3-token speculative decoding

Splitting the model across four chips has a cost. Every layer now needs cross-chip collectives, and on this platform QCCL runs those collectives from the host rather than starting them on the device.

## What carried over, and what did not

The serving layer carried over intact. Modular reused `max serve` for serving and `max benchmark` with the arxiv and ShareGPT datasets, without changing model or serving code. This is the clearest result of the bring-up: the chip-specific work stayed inside the kernels.

The performance claim is weaker. Modular describes Gemma 4 performance on Cloud AI 100 as "on par with existing software solutions." The post does not publish raw latency or throughput tables, so neither side of that comparison can be checked, and a capacity plan cannot rest on it.

Modular names four remaining bottlenecks:

- overhead from converting tensors to the `crouton` layout
- memory movement between VTCM and DDR via DMA
- QCCL collectives that the host drives instead of the device
- custom kernels whose benefit depends on the workload

The last item limits how far the demonstration generalizes. Gemma 4 31B with speculative decoding is one workload. A different model shape or traffic mix may need its own kernels.

## What to do before committing hardware

If you are evaluating Cloud AI 100, the reusable `max serve` layer is the strongest demonstrated result, and the performance claim is the weakest. Run `max benchmark` on your own traffic against your current deployment. Measure time spent in `crouton` conversion and in host-driven collectives at `TP=4` separately from compute time. Those two costs are the ones Modular itself has not yet eliminated.

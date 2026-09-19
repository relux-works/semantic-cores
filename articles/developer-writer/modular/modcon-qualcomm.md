# Modular and Qualcomm: Same code, new silicon

_August 18, 2026_ — [original article](https://www.modular.com/blog/modcon-qualcomm)

---

A new accelerator is not a portability win if every model team has to build a second software stack for it. The useful question is therefore not whether a chip is fast in isolation, but how much of the compiler, model, kernel, and serving path must change before an existing workload can run.

This article answers that question for the reported Qualcomm Cloud AI 100 Ultra bring-up in Modular's MAX and Mojo stack. It follows the path from compiler and runtime foundations, through GPT-2 and Gemma 4, to speculative decoding and a Gemma 4 MoE variant. The measurements and performance claims below are Modular's reported results; the article does not independently reproduce them.

## The decision: extend one stack to another NPU

At the ModCon keynote, Modular announced that Qualcomm Technologies' data-center AI accelerators had been integrated into the Modular Platform. Qualcomm brings decades of high-performance, power-efficient compute across mobile, PCs, automotive, IoT, and networking to purpose-built data-center inference silicon. Modular's stated goal is to make that hardware available through the software stack developers already use for NVIDIA and AMD GPUs.

Following Qualcomm's acquisition of Modular Inc., the roadmap starts with the Qualcomm® Cloud AI 100 and extends to Qualcomm Dragonfly™ AI 200 and future generations. The integration is part of the vertically integrated AI platform built around Mojo and MAX. In the strongest form of the announcement, the same code, abstractions, and developer experience can target Qualcomm silicon; Modular calls this the first ASIC (NPU) integrated into its stack and another proof point for MAX and Mojo portability. "Best-in-class performance" and "Built for Agents" are product claims here, not results established by the bring-up measurements that follow.

The shared thesis is simple: developers and enterprises should be able to select hardware for a workload without rewriting the surrounding software stack. MAX spans compiler, runtime, and model serving, allowing one model implementation to target multiple backends at native performance. Mojo combines Python-level usability with systems-level control for optimized kernels. Modular Cloud provides high-performance endpoints on top of that stack.

Qualcomm Technologies describes its goal this way:

> *"Qualcomm Dragonfly AI Inference solutions leverage decades of compute expertise and bring innovative solutions to solve some of the hardest problems in data center AI. The 'portability-by-design' of Modular's software stack enables rapid integration with Qualcomm Technologies' NPU-based AI accelerator and can free developers from rewriting models, enabling best-in-class AI inference solutions and lower total cost of ownership. Paired with the Qualcomm Dragonfly portfolio, the Modular AI software stack gives customers a silicon-agnostic path to efficient, day-zero performance, real choice in how they deploy AI."*

Modular frames the same decision from the software side:

> *"We built Modular's software stack to be portable by design, so that when new hardware shows up, developers don't have to start over. Qualcomm Technologies' AI accelerators are exactly the kind of purpose-built inference silicon we designed MAX and Mojo for, with a roadmap that gives our users real choice in the data center that’s powered by Modular Cloud. We couldn't be more excited to continue building together."*

## What the bring-up had to prove

Engineers from Modular and Qualcomm Technologies worked together over several months to integrate the Qualcomm Cloud AI 100 Ultra into MAX and Mojo. The reported schedule gives a useful baseline: within weeks of getting matrix-multiplication kernels running on the Qualcomm Cloud AI 100, GPT-2 executed end to end through MAX using the same high-level model definition and host code paths used for NVIDIA and AMD GPUs; the interval from the first Gemma 4 kernel work to a live serving endpoint was under six months.

The integration is described as native rather than bolted on. Mojo compiles to the Qualcomm® Hexagon™ LLVM NPU backend. Hardware features are mapped into the Mojo standard library through the same abstractions used for GPU programming. MAX's device-driver connector connects the Qualcomm Cloud AI 100 to the graph compiler, serving framework, and runtime in the same role that NVIDIA, AMD, and Apple Metal GPUs occupy.

The broader bring-up has four stages:

1. Enable the Mojo compiler, graph compiler, and first kernels on the NPU.
2. Use GPT-2 as a small end-to-end model and establish reproducible baseline numbers.
3. Scale to Gemma 4 31B across four chips and serve it through `max serve`.
4. Add new models and features in days rather than rebuilding the stack in weeks.

The stated result is a move from *Mojo works* to *Gemma 4 serving* in under a quarter. The approach is not a CUDA clone: it is a custom path into a shared software stack.

## Hardware baseline: why this NPU changes the implementation

The Qualcomm Cloud AI 100 Ultra is presented as a performance- and cost-optimized inference solution for generative AI and large language models. One card contains four devices with 32 GB of RAM each; each device contains 16 multi-threaded NSPs. The bring-up uses three important hardware units:

- **HVX**, a vector engine for wide SIMD and elementwise work, mapped to upstream LLVM Hexagon vector intrinsics.
- **HMX**, a matrix engine for GEMM and attention.
- **DMA**, used to move data explicitly between memory regions.

Unlike a modern GPU, the device has no unified memory. It uses on-chip VTCM and off-chip DDR, so performance depends on tiling into VTCM and scheduling DMA transfers deliberately. HMX also expects a packed *crouton layout*, and converting data into that layout has a cost. That cost can make an HVX vector kernel preferable for some shapes.

This is the first practical tradeoff in the port: a common model API does not erase the memory model or the point at which a hardware-specific kernel becomes worthwhile.

## Stage 0: establish dispatch before optimizing models

The first phase set up the compiler backend, compiler passes, and device-specific APIs. Mojo uses upstream LLVM for the Qualcomm target, including the existing LLVM Hexagon DSP backend, so SIMD types and operations lower to Hexagon vector intrinsics. HMX and DMA are exposed through Mojo bindings.

The existing `DeviceContext` API, previously aimed at NVIDIA and AMD GPUs, was adapted to the Qualcomm Cloud AI 100 JIT API. That JIT can create command buffers on each NSP and enqueue host-to-device and device-to-host copies. The adaptation retained the interface while accounting for single-stream dispatch rather than GPU-style multi-dispatch, and for NPU core/thread dimensions rather than GPU blocks and grids.

Kernel signatures exposed another mismatch. Mojo kernels normally receive typed arguments; the QAIC JIT API expects a contiguous pointer array in memory. Instead of adding dedicated compiler passes, the team used Mojo reflection and compile-time features to convert a typed Mojo signature into a QAIC entry point purely in Mojo. The article reports that this simplified the implementation and improved compilation times.

An elementwise operation mapped to a single elementwise kernel generated by the graph compiler served as the first proof of the full path. Once that worked, the team could focus on optimization. The NPU's programming model is still fundamentally different from a GPU: it works in cores and threads rather than grids and blocks, and it is a SIMD device rather than a SIMT device.

The first dispatch check is intentionally small.

**Situation:** validate a QAIC device context, memory copies, compilation, and launch before a model is involved. **Expected behavior:** allocate three device buffers, copy both inputs, compile a wrapper from the typed kernel signature, launch over the NPU cores and threads, synchronize, and copy the result back.

```
# Create the NPU device context.
ctx = DeviceContext(device_id=0, api="qaic")

# Allocate device buffers.
var lhs_device = ctx.enqueue_create_buffer[float_dtype](VECTOR_SIZE)
var rhs_device = ctx.enqueue_create_buffer[float_dtype](VECTOR_SIZE)
var result_device = ctx.enqueue_create_buffer[float_dtype](VECTOR_SIZE)

# Copy inputs host -> device.
ctx.enqueue_copy(lhs_device, lhs_host)
ctx.enqueue_copy(rhs_device, rhs_host)
ctx.synchronize()

# Compile: compile_function auto-generates the QAIC entry-point wrapper
# from the kernel's typed signature.
var kernel_func = ctx.compile_function[vector_add_kernel]()

# Launch across the NPU cores/threads.
ctx.enqueue_function(
    kernel_func,
    lhs_device,
    rhs_device,
    result_device,
    Dim(NUM_CORES),
    Dim(THREAD_MASK),
)
ctx.synchronize()

# Copy result device -> host.
ctx.enqueue_copy(result_host, result_device)
ctx.synchronize()
```

This demonstrates the part of the abstraction that is reusable: the host code can express the same lifecycle while `compile_function` creates the QAIC entry-point wrapper for the typed kernel.

The next check exercises an actual NPU kernel rather than only dispatch.

**Situation:** run vector addition across all NSP threads. **Expected behavior:** `npu_work_range` divides the vector among the threads, and each thread writes its assigned range without changing the host-side launch contract.

```
def vector_add_kernel(
    lhs: UnsafePointer[Float32, MutAnyOrigin],
    rhs: UnsafePointer[Float32, MutAnyOrigin],
    result: UnsafePointer[Float32, MutAnyOrigin],
):
    """Vector addition kernel."""
    # Split the total work across all NSP threads; each gets a sub-range.
    var (start, end) = npu_work_range(VECTOR_SIZE)

    for i in range(start, end):
        result[i] = lhs[i] + rhs[i]
```

Native thread and core-ID functions are available as Mojo functions for kernels. A SIMT programming model could have been imposed on this device, but it is not required. Instead, the stack classifies operations as patterns such as maps and reductions, separates computation from schedule, and supplies SIMT-like abstractions where an algorithm needs them. Heavy kernels such as matmul and attention remain hardware-specific and can reuse existing infrastructure through compile-time conditions.

Qualcomm Technologies engineers participated in co-design because this was the first non-GPU target and the QAIC JIT API was relatively new. The reported result is a more stable, production-ready interface and a faster path for the next NPU. Modular is also working on a more generic `DeviceContext` that hardware companies can use directly.

**Takeaway:** the stack's modularity leaves the NPU-specific work—LLVM lowering, memory movement, dispatch, and kernels—in the foreground while the rest is reused. LLVM and MLIR provide the technical foundations; they do not remove the need to understand the target hardware.

## Stage 1: GPT-2 makes the path measurable

GPT-2 124M was the first complete model on the Qualcomm Cloud AI 100. It is small enough to debug like a "Hello World" but still exercises the complete model pipeline, graph compiler, and a range of operators.

The team wrote an optimized HMX GEMM kernel for arbitrary M/K/N values with VTCM tiling and DMA support. It also implemented LayerNorm, softmax, attention, and the required elementwise patterns. Those Mojo building blocks can be reused across models and validated independently. The graph compiler then enabled the kernels one by one until it could build the complete model.

The first run was roughly **1.6× slower** than the PyTorch implementation used as the Qualcomm Cloud AI 100 baseline. After roughly three weeks of optimization, the reported result reached **6.7× the baseline**. The work included:

- fusing each layer and more than just elementwise operations to reduce kernel-launch overhead;
- writing an HVX GEMV kernel for the M=1 decode shape, avoiding HMX's crouton conversion;
- caching device information and dispatching functions asynchronously to hide driver overhead; and
- applying additional runtime caching and dispatch changes to lower driver cost.

The model enablement itself took only a few days. The team started from the model in its LLM handbook and created a Qualcomm Cloud AI 100 variant with fused operators, then spent weeks optimizing the stack, kernels, and testing infrastructure. The 1.6× and 6.7× figures compare against the cited PyTorch baseline; they do not describe every workload or establish parity with every other accelerator.

The model-instantiation example comes after those kernels are connected.

**Situation:** instantiate the same GPT-2 model through MAX on the active accelerator. **Expected behavior:** select an `Accelerator`, build the model under lazy execution with the chosen dtype, and let the underlying library route the implementation to the active target.

```
import max.experimental.functional as F
from max.driver import CPU, Accelerator, Device
# ... Model definition ...

# ... Model runner ...
dev = Accelerator(0)
with F.lazy(), default_device(dev), default_dtype(DType.float16):
     model = GPT2LMHeadModel(config)
```

The code is intended to be the same for all accelerators; the target-specific implementation is selected beneath it. While GPT-2 was being assembled, other engineers used a test harness to write and optimize Gemma 4 kernels in Mojo without waiting for the full model to run. That parallelism is part of the claimed advantage of the stack.

**Takeaway:** GPT-2 exposed the system-level work early—graph compilation, fusion, and dispatch—while kernel engineers continued independently. The result is reusable infrastructure rather than a one-off model port.

## Stage 2: move from one device to a served Gemma 4

Once GPT-2 was stable, the team connected the kernels to the Gemma 4 model definition. The main differences were kernel complexity and communication: Gemma 4 with an fp16 KV cache does not fit on one SoC, although the GPT-2-validated system fundamentals remain the same.

### Shape the kernels around the hardware

Gemma 4 requires a full attention path, including a paged flash-attention kernel described as the first on the Qualcomm Cloud AI 100. The design is inspired by Flash Attention 4 and uses thread specialization and software pipelining. The implementation also adds rotary embeddings, RMSNorm, and other decoder kernels, with the graph compiler fusing adjacent operations where it can.

The hardware decides which path is efficient. HMX expects packed crouton weights, so conversion is worthwhile only when a large matrix multiply can amortize its cost. For a memory-bound batch-size-1 decode, the implementation routes through a vector-unit GEMV and skips that conversion; at larger batch sizes it switches to HMX. Kernel profiling and parameterization are the evidence used to choose among those paths.

### Scale to four SoCs

A Qualcomm Cloud AI 100 Ultra card has four SoCs, each treated as a device with 32 GB of memory. Gemma 4 31B in fp16 needs roughly 60 GB for weights alone, so it cannot fit on one SoC and is sharded across the four devices with tensor parallelism (`TP=4`). QCCL exposes all-reduce, broadcast, and all-gather collectives through a host interface.

Tensor parallelism makes the layout explicit: QKV and MLP-up projections are column-parallel; attention-output and MLP-down projections are row-parallel. Each layer needs an all-reduce to assemble the partial results. The work was not fully validated until distributed matrix multiplication ran across all four SoCs with sharded weights and activations.

QCCL is relatively recent and host-driven rather than device-initiated, so it adds overhead compared with other communication solutions. Reducing that overhead remains ongoing work. This is an important limit on the portability story: using the same model and serving path does not make inter-device communication free.

### Validate the served model

The team first ran an engine benchmark and confirmed that Gemma 4 31B output matched the reference fp16 model within tolerance. It then used `max serve` with the same model architecture, without changing the model or serving environment, and reused `max benchmark` for workloads such as arxiv and ShareGPT. The article reports Gemma 4 performance on par with existing software solutions for the Qualcomm Cloud AI 100.

Further optimizations included MXFP6 weights, converted before model loading, and an int8 KV cache that roughly halved KV-cache usage without significant accuracy loss. Going from one device to four required enabling the communication layer rather than changing the model code; once the model was enabled, the reported `max serve` path was straightforward.

The boundary around those results is concrete: the article names a tolerance check and example workloads but does not provide enough raw benchmark data here to reproduce the performance comparison or generalize it to every batch size and traffic pattern.

## Stage 3: turn new features into incremental work

After dense Gemma 4 was serving, the team added speculative decoding and the Gemma 4 Mixture-of-Experts variant over the following three weeks. Both reused the existing serving, sharding, and kernel infrastructure instead of introducing a new serving architecture.

### Speculative decoding

Large language models generate one token at a time, making each step memory-bound. Speculative decoding uses a small, fast draft model to propose three tokens ahead, then has the large Gemma 4 model verify those proposals in one forward pass. Accepted proposals allow several tokens to be produced for the cost of one large-model step.

The implementation uses the smaller Gemma 4 assistant weights as the draft model and verifies against the 31B dense model. On Cloud AI 100, the dense decode path can increase M from 1 to 4, group GEMV into one GEMM, and use HMX for the flash-attention kernel, while the M=1 draft model continues to use the faster HVX GEMV. No serving-architecture change was required: the same `max serve` path, tensor-parallel sharding, and kernels schedule the smaller weights as part of the model pipeline.

### Mixture of Experts

Google's Gemma 4 MoE variant is a 26B model with 3.8B active parameters per token, routed through multiple MLP experts. Most of the dense model's architecture is shared—attention, RMSNorm, RoPE, paged KV cache, and the speculative-decoding implementation.

The new work is a router kernel for the top-k decision and grouped matmul for evaluating selected experts. Because the existing graph-compiler optimizations and target infrastructure are reused, the article describes this as an incremental enablement task.

QCCL's current communication primitives are synchronized through the host, and its in-kernel variant is not yet available. The team therefore serves the MoE model with tensor parallelism rather than expert parallelism, avoiding a potentially slow all-to-all operation. If in-kernel QCCL communication becomes available, an expert-parallel variant can be implemented and tuned for different workloads. The reported time to enable and tune each advanced feature was a couple of days.

## What the result proves—and what it does not

Three parts of the result matter more than the headline "Gemma 4 in less than a quarter":

1. **Portability by construction.** The team did not fork the model, graph compiler, or serving layer. Hardware targets live in one repository and share most of the code. The same `DeviceContext` abstraction now reaches an NPU with a different execution model, and the same model definition runs on one device, across four devices, and in `max serve`.
2. **Early risk reduction.** Mojo support, a GPT-2 "Hello World," and the first kernels exposed the hard parts before the larger Gemma 4 effort. That creates a stronger starting point for future models.
3. **Hardware/software co-design.** The implementation stressed the Qualcomm JIT API. Working directly with Qualcomm Technologies engineers shortened the loop on functionality and performance issues, while vendor documentation and technical sessions turned a functional backend into a performant implementation.

The result is a stack serving tokens in Modular Cloud with room for more hardware and models. Modular also reports heavy use of agentic tools and skills to optimize kernels, port models to MAX, run benchmarks, and analyze results; the team has built an initial knowledge base for Qualcomm Dragonfly so those workflows can get context faster.

The next target is Qualcomm Dragonfly AI 200. Mojo compiler support already works on the device and GPT-2 can run there. The remaining work includes validating the rest of the stack for more memory and higher matrix throughput. Dragonfly AI 200 adds native fp8 and bf16 support, which the stack already supports for both types natively. All-reduce cost in decode, context length, and additional models remain open engineering problems.

For a team evaluating this path, the concrete decision is to reuse the common model and serving layer while measuring the target-specific costs: crouton conversion, VTCM/DMA movement, host-driven collectives, and workload-dependent kernel choices. The bring-up demonstrates that a modern model reached a live endpoint on a new hardware class in under six months; it does not eliminate the need to benchmark the workload that matters to you.

------------------------------------------------------------------------

*Snapdragon Qualcomm branded products are products of Qualcomm Technologies, Inc. and/or its subsidiaries. Snapdragon, Qualcomm, Qualcomm Dragonfly, and Hexagon are trademarks or registered trademarks of Qualcomm Incorporated.*

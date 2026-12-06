# Step 1: Fixed Reference Model and Representative Calculations

## 1. Primary model decision

The primary reference model is fixed as **Qwen/Qwen3.8-Flash-Next**.

- Model card: https://huggingface.co/Qwen/Qwen3.8-Flash-Next
- Official configuration: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json
- Official Qwen technical report linked by the model card: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- Official Qwen blog linked by the model card: https://qwen.ai/blog?id=qwen3.8-flash-next

The model card describes this release as an open-weight experimental preview of the architecture intended to underpin Qwen4. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next

The model card's metadata names the license `qwen-community-1.0`; we do not carry over the earlier model's license. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/README.md

**Scope guardrail:** Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.

This is inference-only study. Training, the vision encoder, datasets, paid APIs, and model-weight downloads are excluded. No SystemVerilog or chip-design tools are part of Step 1.

The blog page returned only its title to our text extractor. No architectural fact below depends on that page; the accessible model card, configuration, and linked technical report are the evidence used.

## 2. Facts copied from official documentation

| Architectural fact | Official value | Exact source URL |
|---|---|---|
| Language-model parameters | 125B total, 6B activated; additionally 51B n-gram embedding and 4B MTP parameters | https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| Hidden width | `text_config.hidden_size = 2560` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| Layers | `text_config.num_hidden_layers = 48` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| Repeating layout | 12 groups of three Gated DeltaNet→MoE layers followed by one Qwen Sparse Attention→MoE layer | https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| Gated DeltaNet heads | 16 key/query heads and 48 value heads | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| Gated DeltaNet head dimensions | Key and value head dimensions are both 128 | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| Gated DeltaNet short convolution | `linear_conv_kernel_dim = 4` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| Gated DeltaNet recurrent-state format field | `mamba_ssm_dtype = float32` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| QSA core attention | 24 query heads, 2 key/value heads, head dimension 256 | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| QSA indexer | Four query heads, one shared key head, indexer head dimension 128 | https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| QSA blocking and budget | Compression ratio 4; token budget 2048 | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| QSA selection rule | Up to 512 complete blocks per query, plus tokens in the final incomplete block | https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf |
| MoE routing | 512 experts; each token activates 10 routed experts plus 1 shared expert | https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| Routed/shared expert intermediate width | Both configuration fields are 640 | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| N-gram embedding | Bigram/trigram embedding at layer 2; base n-gram vocabulary size 20,000,000 | https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| N-gram memory placement | N-gram tables are held off the accelerator and prefetched from host memory | https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf |
| Native language-model format | `text_config.dtype = bfloat16` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| Native context length | 262,144 tokens; the card describes extension to 1,000,000 tokens | https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| MTP | One multi-token-prediction layer is documented | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |

MTP (multi-token prediction) and the vision encoder are not included in our selected operators.

## 3. Architecture in simple language

### Prefill and decode

A **token** is a piece of text represented by an integer.

- **Prefill** is the prompt-reading phase. The model processes the input tokens and creates the initial saved information needed later. In this hybrid model, that includes Gated DeltaNet recurrent states and QSA-related attention information—not a standard KV cache in every layer. The hybrid prefill/decode behavior is discussed at https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- **Decode** is the answer-writing phase. One new token is processed using saved information from earlier tokens. Our decode examples use batch size 1 and exclude speculative MTP, so one ordinary decode step has one new token row.

### Gated DeltaNet

Gated DeltaNet (GDN) is a recurrent token mixer: it carries a summary forward instead of comparing every new token with every earlier token.

For each head, the technical report defines a matrix state `S_t` with shape `d_k × d_v`. A decay gate (a learned “how much to retain” control) scales the old state. A write gate updates it using the difference between the new value and the value already associated with the key. A query then reads the updated state. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

The report also documents short causal convolutions before the recurrence, L2 normalization of queries/keys, and a sigmoid output gate. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

**Derived per-head state shape:** the configuration gives `d_k = 128` and `d_v = 128`, so the documented per-head recurrent matrix is `128 × 128 = 16,384` values. Configuration source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json

This state has a fixed shape as sequence length grows. It is **not a token-by-token KV cache**. The exact per-layer packing across 16 QK heads and 48 value heads, plus all short-convolution buffers, is not fully specified in the three sources; we therefore do not claim a total byte count.

### Qwen Sparse Attention

Qwen Sparse Attention (QSA) first decides which earlier context deserves attention, then performs attention over that selected set.

1. The indexer creates one key vector per token using four query heads and one shared key head. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
2. Non-overlapping groups of four tokens are averaged into compressed block keys. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json and https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
3. The indexer scores blocks and selects up to 512 complete blocks. Their expansion gives up to `512 × 4 = 2048` selected tokens. Tokens in the final incomplete block are also included. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
4. The core attention uses 24 query heads and two key/value heads with head dimension 256. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json

QSA limits the selected set used by a query; it does **not** turn QSA layers into fixed-size GDN state. Token attention information and compressed indexer information are distinct from GDN recurrent state.

### Mixture-of-Experts routing

Mixture-of-Experts (MoE) is a collection of small feed-forward networks called experts. A router chooses which experts process each token. Here, a token uses 10 routed experts and one shared expert out of 512 routed experts. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next

The shared expert processes every token. A routed expert processes only tokens assigned to it. The technical report identifies SwiGLU feed-forward projections as logically separate operators even when stored in fused matrices. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

Our matrix shapes describe one logical expert projection at a time, not all 512 experts and not a particular fused serving kernel.

### N-gram Embedding

An n-gram is a short token sequence, such as a bigram (two tokens) or trigram (three tokens). N-gram Embedding uses these local sequences as lookup keys into embedding tables and adds retrieved vectors to token representations. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

The released model places bigram/trigram embedding at layer 2. Its tables provide capacity through lookup and host-memory prefetching rather than through a large matrix multiplication for every token. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next and https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

N-gram lookup is not selected as a Mini-NPU matrix multiplication. Exact hash/address mapping and physical table organization are not specified in the sources used and remain unknown.

### Long-context memory behavior

| Layer/component | Saved information | Behavior as context grows | Evidence status and exact source |
|---|---|---|---|
| Gated DeltaNet | Per-head recurrent matrix `S_t`; short-convolution information also exists | Recurrent matrix shape is fixed; old information is content-dependently decayed and overwritten | Fact: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf |
| QSA core attention | Attention-related token keys/values are needed for selected-token attention | Retained token attention information can grow with context even though each query uses a bounded selected set | Derived from QSA core attention and the report's KV-cache discussion: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf |
| QSA indexer | Compressed block keys, with one shared indexer key head of width 128 | One complete-block representation per four tokens; serving-side storage/recomputation is implementation-specific | Facts and derivation: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf |
| Gated Residual | Four residual branches, bottleneck rank 320 | This is a widened residual stream, not a per-token KV cache | Fact: https://huggingface.co/Qwen/Qwen3.8-Flash-Next |
| N-gram Embedding | Large lookup tables held off accelerator | Table size is not a growing conversation cache; local n-grams determine lookups | Fact: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf |

The exact serialized cache layout, memory allocation, and cache dtypes for a particular inference framework are unknown from the model card, configuration, and report. We therefore give no cache-byte claim.

## 4. Selected representative matrix operations

`M × K` is the left matrix shape and `K × N` is the right matrix shape. The result is `M × N`. One MAC (multiply-accumulate) is one multiplication plus an accumulation; MAC counts below are workload counts, not performance results.

### OP1 — Shared-expert up projection, prefill

**Official facts:** hidden width 2560; shared-expert intermediate width 640; one shared expert. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json and https://huggingface.co/Qwen/Qwen3.8-Flash-Next

**Assumptions:** text-only batch `B = 1`, prompt length `S = 128`, ordinary prefill, and the logical up projection isolated from fused storage. The shared expert receives every token.

**Dimensions derived:**

```text
M = B × S = 1 × 128 = 128
K = text_config.hidden_size = 2560
N = text_config.shared_expert_intermediate_size = 640

X[128,2560] × W_up[2560,640] → U[128,640]
MACs = 128 × 2560 × 640 = 209,715,200
```

The sequence length 128 is our declared example, not a configuration limit. Router work, routed experts, the gate projection, and the down projection are outside this row.

### OP2 — QSA core query–key scores, decode, one query head

**Official facts:** core head dimension 256; compression ratio 4; token budget 2048; up to 512 selected complete blocks plus any final incomplete-tail tokens. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json and https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf

**Assumptions:** batch size 1; one ordinary decode token; one of the 24 core query heads; enough history to select 512 complete blocks; the decode position is aligned so there are no incomplete-tail tokens; no MTP.

**Dimensions derived:**

```text
Selected complete blocks = indexer_budget / indexer_compress_ratio
                         = 2048 / 4 = 512
Selected tokens N = 512 × 4 = 2048
M = one decode query = 1
K = text_config.head_dim = 256

q[1,256] × K_selected^T[256,2048] → scores[1,2048]
MACs per query head = 1 × 256 × 2048 = 524,288
```

This row isolates score calculation, not softmax, weighted values, indexer scoring, top-k selection, or other heads. If an incomplete tail exists, its tokens must be added to `N`; if fewer than 512 blocks are available, `N` is smaller.

### OP3 — One routed expert's down projection, decode

**Official facts:** routed-expert intermediate width 640; hidden width 2560; 10 routed experts are active per token. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json and https://huggingface.co/Qwen/Qwen3.8-Flash-Next

**Assumptions:** batch size 1, one ordinary decode token, one of the token's selected routed experts, and no MTP. This expert therefore receives one token row.

**Dimensions derived:**

```text
M = B × one decode token = 1 × 1 = 1
K = text_config.moe_intermediate_size = 640
N = text_config.hidden_size = 2560

H_expert[1,640] × W_down[640,2560] → Y[1,2560]
MACs = 1 × 640 × 2560 = 1,638,400
```

The actual expert index is input-dependent and unknown without running the model, but it does not change this per-expert shape. The other nine routed experts and the shared expert are not included in this row.

Machine-readable versions are in `operator_shapes.csv`.

## 5. Native format versus planned hardware format

- **Documented native model format:** BFloat16 (BF16), from `text_config.dtype = bfloat16`. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json
- **Documented GDN state-related field:** `mamba_ssm_dtype = float32`. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json
- **Our planned hardware target:** INT8 (8-bit integer) matrix multiplication. This is a design choice, not the original model's documented native format.
- **Unknown:** accuracy after any future INT8 quantization. No accuracy preservation is claimed; evaluation belongs to a later step.

## 6. Explicit unknowns and exclusions

1. Exact inference-framework cache serialization, allocation, and all cache dtypes are unknown.
2. Total per-layer GDN state packing across all heads and convolution buffers is not claimed.
3. Real QSA selected block indices and tail size depend on the input and position.
4. Real MoE expert identities depend on routing and are unknown without inference.
5. N-gram hash/address mapping and physical table organization are not specified in the sources used.
6. Fused kernels may tile or combine operations; our shapes are logical mathematical operations, not implementation-specific tiles.
7. Training, vision, complete-model execution, MTP, performance, power, area, and accuracy evaluation are excluded.

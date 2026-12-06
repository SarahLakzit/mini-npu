# Project 1 — Step 1 Summary

## Fixed target and scope

The primary reference model is **Qwen/Qwen3.8-Flash-Next**. Official model card: https://huggingface.co/Qwen/Qwen3.8-Flash-Next

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

Step 1 studies language-model inference only. Training, the vision encoder, model-weight downloads, paid APIs, large datasets, SystemVerilog, and chip-design tools are excluded.

## Selected calculation shapes

| ID | Operation and workload | M | K | N | Derivation | Exact source URL |
|---|---|---:|---:|---:|---|---|
| OP1 | Shared-expert up projection; prefill; batch 1; assumed 128-token prompt | 128 | 2560 | 640 | `M=1×128`; `K=hidden_size`; `N=shared_expert_intermediate_size` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| OP2 | QSA query–key scores for one core query head; decode; batch 1; full selected-token budget with no tail | 1 | 256 | 2048 | `M=1`; `K=head_dim`; `N=(indexer_budget/indexer_compress_ratio)×4=512×4` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |
| OP3 | Down projection for one selected routed expert; decode; batch 1; one token | 1 | 640 | 2560 | `M=1`; `K=moe_intermediate_size`; `N=hidden_size` | https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json |

The corresponding operation counts are 209,715,200 MACs for OP1, 524,288 MACs per query head for OP2, and 1,638,400 MACs for OP3. These are arithmetic workload counts, not speed or efficiency measurements. Full assumptions are in `workload/operator_shapes.csv`.

## Facts, derivations, assumptions, and unknowns

### Facts copied from official documentation

- The backbone has 48 layers arranged as 12 repetitions of three Gated DeltaNet layers followed by one QSA layer. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next
- Gated DeltaNet uses a fixed-shape recurrent matrix state rather than a token-by-token KV cache. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- QSA selects up to 512 complete four-token blocks and also includes final incomplete-block tail tokens. Source: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- Each token activates 10 routed experts and one shared expert. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next
- N-gram Embedding uses local bigram/trigram lookups at layer 2; tables are held off accelerator and prefetched from host memory. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next and https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- The native language-model format is BFloat16 (`text_config.dtype = bfloat16`). Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json

### Dimensions we derived

- The 48-layer pattern contains `12×3=36` Gated DeltaNet layers and `12×1=12` QSA layers. Derived from: https://huggingface.co/Qwen/Qwen3.8-Flash-Next
- A GDN per-head recurrent state is `128×128`, from the report's `d_k×d_v` rule and the configuration's two 128-wide head dimensions. Sources: https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf and https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json
- QSA's full complete-block selection contains `2048/4×4=2048` tokens. Sources: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json and https://github.com/QwenLM/Qwen3.8-Flash-Next/blob/main/tech_report.pdf
- OP1, OP2, and OP3 use the M/K/N derivations shown above and in the CSV.

### Assumptions we made

- Text-only inference, batch size 1, and no speculative MTP in the selected examples.
- OP1 uses a 128-token prompt. This is an example workload, not a model restriction.
- OP2 uses enough history for 512 selected complete blocks and an aligned position with no incomplete-tail tokens. Real `N` can be smaller or can include tail tokens.
- OP3 isolates one of the 10 routed experts selected for one decode token.
- All shapes are logical mathematical operations, not fused-kernel or hardware-tile shapes.

### Details that remain unknown

- Exact serving-framework cache serialization, allocation, and all cache dtypes.
- Total GDN state packing across all heads and short-convolution buffers.
- Input-dependent QSA block indices, actual tail size, and MoE expert identities.
- N-gram hash/address mapping and physical table organization.
- Any future INT8 accuracy effect; no accuracy preservation is claimed.

## Number-format boundary

The original language model is documented as **BF16** (BFloat16), not INT8. Source: https://huggingface.co/Qwen/Qwen3.8-Flash-Next/raw/main/config.json

Our planned Mini-NPU uses **INT8** (8-bit integer) calculations as a future hardware design choice. No quantization or accuracy evaluation has been performed.

## Step 1 limits

No performance, power, area, or accuracy claims are made. No benchmark results are produced. No model inference, complete-model implementation, 3D visual, cloud purchase, or heavy tool installation occurred.

## Five questions to check understanding

1. Why is it incorrect to say that every layer in this model uses a standard KV cache?
2. For OP1, which configuration fields determine `K` and `N`, and why is `M=128`?
3. Why does OP2 use `N=2048`, and how can an incomplete tail change it?
4. What is the difference between the model's native BF16 format and our planned INT8 hardware?
5. In OP3, why is `M=1`, and what does “10 routed experts plus one shared expert” mean?

## Proposed Step 2 plan — not started

1. Build a small trusted Python answer key (**golden model**) for logical matrix multiplication.
2. Represent OP1, OP2, and OP3 explicitly, while using tiny deterministic test vectors to check the arithmetic before handling the full logical dimensions.
3. Save inputs, expected outputs, and reproducible run instructions without downloading model weights.
4. Test edge cases such as matrix orientation, accumulation order, and QSA selected-length variation.
5. Keep INT8 quantization, accuracy evaluation, and SystemVerilog out of Step 2 until their scopes are separately agreed.

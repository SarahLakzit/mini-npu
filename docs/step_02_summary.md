# Project 1 — Step 2 Summary

## Status and fixed scope

**Step 2 complete: 18 tests run, zero failures, zero errors — OK.**

The fixed reference model remains **Qwen/Qwen3.8-Flash-Next**. The OP1–OP3 definitions and assumptions in `workload/operator_shapes.csv` were not changed.

**Our Mini-NPU will accelerate selected calculations derived from the Qwen3.8-Flash-Next architecture. It will not run or accelerate the complete model.**

Step 2 is a lightweight, exact software answer key (**golden model**) for logical matrix multiplication. It is not a quantized model, full-model implementation, hardware simulation, or accuracy evaluation.

## What the golden model does

`golden_model/matmul.py` accepts rectangular two-dimensional lists of Python integers. For A with shape M×K and B with shape K×N, it returns C with shape M×N:

```text
C[i][j] = sum over every k from 0 through K-1 of A[i][k] * B[k][j]
```

The implementation uses explicit loops and exact Python integer arithmetic. It has no saturation, overflow simulation, rounding, scaling, or quantization. It rejects empty matrices, empty rows, ragged rows, non-integer values, and incompatible inner dimensions with useful errors.

`golden_model/qsa.py` provides the declared test-shape calculation:

```text
selected_tokens = 4 * complete_blocks + incomplete_tail_tokens
```

It accepts 0–512 complete blocks and a tail of 0–3 tokens. These tests do not predict real input-dependent QSA block selections.

## Test-vector locations

The five human-auditable JSON files are under `golden_model/vectors/`:

1. `conventional_2x3_by_3x2.json`
2. `zero_and_negative_values.json`
3. `k_equals_one.json`
4. `non_square_3x2_by_2x4.json`
5. `full_k_accumulation.json`

Each file contains A, B, the independently written expected output, and hand-written expected-output calculations. The accumulation vector produces 4321; stopping before the final K product would incorrectly produce 321.

### Tiny conventional example

```text
A = [[1, 2, 3],
     [4, 5, 6]]

B = [[7,  8],
     [9, 10],
     [11, 12]]

A × B = [[ 58,  64],
         [139, 154]]
```

For example, `C[0][0] = 1*7 + 2*9 + 3*11 = 58`.

## Exact reproduction commands

Run from the `mini-npu` project root.

Using the Makefile:

```bash
make test
```

Equivalent direct Python command:

```bash
python3 -m unittest discover -s verification -p "test_*.py" -v
```

Both commands were executed. Each reported:

```text
Ran 18 tests

OK
```

The suite in `verification/test_golden_model.py` covers every saved vector, matrix orientation, incompatible dimensions, ragged and empty matrices, full K accumulation, exact large integers, non-integer rejection, fixed OP1–OP3 metadata, every CSV MAC product, full-dimension shape checks without allocation, and QSA selected lengths and bounds.

## Memory-saving decision

Full OP1–OP3 input, weight, and output matrices were **not materialized**. The tests load their M/K/N metadata from `workload/operator_shapes.csv`, verify each `MACs == M × K × N`, and check input/output shape relationships using small tuples only.

The full-size outputs have not been generated in Step 2. This avoids large memory allocations while preserving the fixed logical dimensions for later hardware verification.

## Dependencies and downloads

- Python 3 standard library only; no packages were installed.
- No NumPy or other numerical library was used.
- No model weights, datasets, or paid services were downloaded or used.

## Remaining limitations

- Exact integer arithmetic does not model INT8 overflow, quantization, scaling, BF16, or hardware rounding.
- No accuracy claim is made for the original model or any future quantized version.
- Small vectors validate logical arithmetic, not hardware timing, memory movement, performance, power, or area.
- QSA tests use declared block counts and tails, not real routing or selection decisions.
- Full OP1–OP3 numerical outputs have not been generated.
- No full-model inference, SystemVerilog, Verilator, cocotb, architecture comparison, physical design, or cloud service was added.

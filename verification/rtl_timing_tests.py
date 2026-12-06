"""Step 7 exact-cycle RTL checks for the unchanged fixed 4x4 Mini-NPU."""

import csv
import json
import os
from pathlib import Path
import re
import sys

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from golden_model.matmul import matmul  # noqa: E402
from timing.cycle_model import (  # noqa: E402
    DEFAULT_RANDOM_CASES,
    DEFAULT_RANDOM_SEED,
    all_cases,
    predict_case,
    save_case_inventory,
)

R = 4
C = 4
T_K = 4
RESULTS = ROOT / "results"
FAILURES = RESULTS / "step_07_failures"
RESULTS.mkdir(parents=True, exist_ok=True)
FAILURES.mkdir(parents=True, exist_ok=True)

BASE_SEED = int(os.environ.get("MINI_NPU_TIMING_BASE_SEED", str(DEFAULT_RANDOM_SEED)))
RANDOM_CASES = int(os.environ.get("MINI_NPU_TIMING_RANDOM_CASES", str(DEFAULT_RANDOM_CASES)))
SELECTED_CASE = os.environ.get("MINI_NPU_TIMING_CASE")
REPLAY_FILE = os.environ.get("MINI_NPU_TIMING_REPLAY_FILE")
ARTIFACT_PREFIX = os.environ.get("MINI_NPU_TIMING_ARTIFACT_PREFIX", "step_07")

# SystemVerilog enum values in mini_npu_top.sv.
S_IDLE = 0
S_LOAD = 1
S_EXECUTE = 2
S_DRAIN = 3
S_WRITEBACK = 4
S_DONE = 5
S_ERROR = 6
STATE_NAMES = {
    S_IDLE: "IDLE",
    S_LOAD: "LOAD",
    S_EXECUTE: "EXECUTE",
    S_DRAIN: "DRAIN",
    S_WRITEBACK: "WRITEBACK",
    S_DONE: "DONE",
    S_ERROR: "ERROR",
}


def safe_int(signal):
    try:
        return int(signal.value)
    except (ValueError, TypeError):
        return -1


def signed32(value):
    value = int(value)
    return value - (1 << 32) if value & (1 << 31) else value


def make_a_stream(case):
    stream = []
    for m0 in range(0, case["M"], R):
        for n0 in range(0, case["N"], C):
            del n0
            for k0 in range(0, case["K"], T_K):
                for r in range(R):
                    for t in range(T_K):
                        row = m0 + r
                        column = k0 + t
                        real = row < case["M"] and column < case["K"]
                        stream.append(
                            (
                                case["a"][row][column] if real else 0,
                                int(r == R - 1 and t == T_K - 1),
                            )
                        )
    return stream


def make_b_stream(case):
    stream = []
    for m0 in range(0, case["M"], R):
        del m0
        for n0 in range(0, case["N"], C):
            for k0 in range(0, case["K"], T_K):
                for t in range(T_K):
                    for c in range(C):
                        row = k0 + t
                        column = n0 + c
                        real = row < case["K"] and column < case["N"]
                        stream.append(
                            (
                                case["b"][row][column] if real else 0,
                                int(t == T_K - 1 and c == C - 1),
                            )
                        )
    return stream


class TimingDriver:
    def __init__(self, dut):
        self.dut = dut

    def snapshot(self):
        dut = self.dut
        return {
            "state": safe_int(dut.state),
            "execute_cycle": safe_int(dut.execute_cycle),
            "drain_count": safe_int(dut.drain_count),
            "busy": safe_int(dut.busy),
            "done": safe_int(dut.done),
            "error": safe_int(dut.error),
            "error_code": safe_int(dut.error_code),
            "a_ready": safe_int(dut.a_in_ready),
            "a_valid": safe_int(dut.a_in_valid),
            "a_data": safe_int(dut.a_in_data),
            "a_last": safe_int(dut.a_in_last),
            "b_ready": safe_int(dut.b_in_ready),
            "b_valid": safe_int(dut.b_in_valid),
            "b_data": safe_int(dut.b_in_data),
            "b_last": safe_int(dut.b_in_last),
            "out_valid": safe_int(dut.out_valid),
            "out_ready": safe_int(dut.out_ready),
            "out_data": signed32(dut.out_data.value),
            "out_m0": safe_int(dut.out_m0),
            "out_n0": safe_int(dut.out_n0),
            "out_row": safe_int(dut.out_row),
            "out_col": safe_int(dut.out_col),
            "out_last": safe_int(dut.out_last),
        }

    async def cycle(
        self,
        rst_n=1,
        start=0,
        m=0,
        k=0,
        n=0,
        a_valid=0,
        a_data=0,
        a_last=0,
        b_valid=0,
        b_data=0,
        b_last=0,
        out_ready=1,
    ):
        # Match the approved convention: drive after falling edge, sample settled
        # pre-edge handshakes, then sample state/done after the rising edge.
        await FallingEdge(self.dut.clk)
        self.dut.rst_n.value = rst_n
        self.dut.start.value = start
        self.dut.M.value = m
        self.dut.K.value = k
        self.dut.N.value = n
        self.dut.a_in_valid.value = a_valid
        self.dut.a_in_data.value = a_data & 0xFF
        self.dut.a_in_last.value = a_last
        self.dut.b_in_valid.value = b_valid
        self.dut.b_in_data.value = b_data & 0xFF
        self.dut.b_in_last.value = b_last
        self.dut.out_ready.value = out_ready
        await ReadOnly()
        pre = self.snapshot()
        await RisingEdge(self.dut.clk)
        await ReadOnly()
        post = self.snapshot()
        return pre, post

    async def reset(self):
        for _ in range(2):
            await self.cycle(rst_n=0, out_ready=0)
        _, post = await self.cycle(out_ready=0)
        if not (
            post["state"] == S_IDLE
            and post["busy"] == 0
            and post["done"] == 0
            and post["error"] == 0
            and post["out_valid"] == 0
        ):
            raise AssertionError("Timing driver did not reach a clean IDLE state")

    async def start(self, m, k, n):
        return await self.cycle(start=1, m=m, k=k, n=n)


async def run_case(driver, case):
    prediction = predict_case(case)
    expected = matmul(case["a"], case["b"])
    actual = [None] * (case["M"] * case["N"])
    a_stream = make_a_stream(case)
    b_stream = make_b_stream(case)
    output_tiles = prediction["output_tile_details"]

    arithmetic_errors = []
    protocol_errors = []
    timing_errors = []
    state_cycles = {name: 0 for name in STATE_NAMES.values()}
    observed_input_stalls = [
        {"s_A": 0, "s_B": 0}
        for _ in range(prediction["K_tile_passes"])
    ]
    observed_backpressure = [0] * prediction["output_tiles"]

    seen = set()
    a_position = 0
    b_position = 0
    pass_index = 0
    a_in_pass = 0
    b_in_pass = 0
    load_cycle = 0
    tile_index = 0
    outputs_in_tile = 0
    output_offer_active = False
    output_stalls_left = 0
    first_output_valid_seen = False
    ready_low_copy_seen = False
    previous_output_stall = False
    previous_output = None
    previous_a_block = False
    previous_b_block = False
    previous_a_offer = None
    previous_b_offer = None

    cycles = 0
    final_output_cycle = None
    done_cycle = None
    done_seen = False
    done_exactly_one_cycle = False

    await driver.reset()
    pre_start, post = await driver.start(case["M"], case["K"], case["N"])
    if not (
        pre_start["state"] == S_IDLE
        and post["state"] == S_LOAD
        and post["busy"] == 1
        and post["done"] == 0
        and post["error"] == 0
    ):
        protocol_errors.append("start was not accepted with the approved IDLE-to-LOAD transition")

    watchdog = max(2000, 4 * prediction["predicted_operation_cycles_after_start"] + 100)
    while not done_seen and cycles < watchdog:
        current_state = safe_int(driver.dut.state)
        current_out_valid = safe_int(driver.dut.out_valid)

        a_data, a_last = (
            a_stream[a_position] if a_position < len(a_stream) else (0, 0)
        )
        b_data, b_last = (
            b_stream[b_position] if b_position < len(b_stream) else (0, 0)
        )
        if current_state == S_LOAD and a_in_pass < 16:
            a_valid = int(load_cycle not in case["input_valid_low"][pass_index]["a"])
        else:
            a_valid = 0
        if current_state == S_LOAD and b_in_pass < 16:
            b_valid = int(load_cycle not in case["input_valid_low"][pass_index]["b"])
        else:
            b_valid = 0

        if current_out_valid:
            first_output_valid_seen = True
            if not output_offer_active:
                output_stalls_left = case["output_stall_lengths"][len(seen)]
                output_offer_active = True

        if case["ready_low_until_first_valid"] and not first_output_valid_seen:
            out_ready = 0
        elif current_out_valid and output_stalls_left > 0:
            out_ready = 0
            output_stalls_left -= 1
        else:
            out_ready = 1

        pre, post = await driver.cycle(
            m=case["M"], k=case["K"], n=case["N"],
            a_valid=a_valid, a_data=a_data, a_last=a_last,
            b_valid=b_valid, b_data=b_data, b_last=b_last,
            out_ready=out_ready,
        )
        cycles += 1

        state_name = STATE_NAMES.get(pre["state"], f"UNKNOWN_{pre['state']}")
        state_cycles[state_name] = state_cycles.get(state_name, 0) + 1

        a_fire = pre["a_valid"] and pre["a_ready"]
        b_fire = pre["b_valid"] and pre["b_ready"]
        out_fire = pre["out_valid"] and pre["out_ready"]

        if previous_a_block:
            current_offer = (pre["a_valid"], pre["a_data"], pre["a_last"])
            if current_offer != previous_a_offer:
                protocol_errors.append("A valid/data/last changed while ready was low")
        if previous_b_block:
            current_offer = (pre["b_valid"], pre["b_data"], pre["b_last"])
            if current_offer != previous_b_offer:
                protocol_errors.append("B valid/data/last changed while ready was low")
        if previous_output_stall:
            current_output = tuple(
                pre[key]
                for key in (
                    "out_valid", "out_data", "out_m0", "out_n0",
                    "out_row", "out_col", "out_last",
                )
            )
            if current_output != previous_output:
                protocol_errors.append("output changed while backpressured")

        if pre["state"] == S_LOAD:
            if a_in_pass < 16 and not pre["a_valid"]:
                observed_input_stalls[pass_index]["s_A"] += 1
            if b_in_pass < 16 and not pre["b_valid"]:
                observed_input_stalls[pass_index]["s_B"] += 1
            load_cycle += 1

        if pre["out_valid"] and not pre["out_ready"]:
            if tile_index >= len(observed_backpressure):
                protocol_errors.append("backpressure occurred after the final output tile")
            else:
                observed_backpressure[tile_index] += 1

        if (
            case["ready_low_until_first_valid"]
            and pre["state"] == S_WRITEBACK
            and not pre["out_valid"]
            and not pre["out_ready"]
        ):
            ready_low_copy_seen = True

        if a_fire:
            a_position += 1
            a_in_pass += 1
        if b_fire:
            b_position += 1
            b_in_pass += 1

        if pre["state"] == S_LOAD and a_in_pass == 16 and b_in_pass == 16:
            if post["state"] != S_EXECUTE:
                protocol_errors.append(f"K-tile pass {pass_index} did not enter EXECUTE")
            pass_index += 1
            a_in_pass = 0
            b_in_pass = 0
            load_cycle = 0

        if out_fire:
            row = pre["out_m0"] + pre["out_row"]
            column = pre["out_n0"] + pre["out_col"]
            coordinate = (row, column)
            if row < 0 or row >= case["M"] or column < 0 or column >= case["N"]:
                protocol_errors.append(f"padded/invalid output coordinate {coordinate}")
            elif coordinate in seen:
                protocol_errors.append(f"duplicate output coordinate {coordinate}")
            else:
                index = row * case["N"] + column
                actual[index] = pre["out_data"]
                if pre["out_data"] != expected[row][column]:
                    arithmetic_errors.append(
                        f"C[{row}][{column}] expected {expected[row][column]}, "
                        f"observed {pre['out_data']}"
                    )
                seen.add(coordinate)

            expected_last = len(seen) == case["M"] * case["N"]
            if pre["out_last"] != int(expected_last):
                protocol_errors.append("out_last did not identify exactly the final real output")

            output_offer_active = False
            outputs_in_tile += 1
            if tile_index >= len(output_tiles):
                protocol_errors.append("output arrived after the final tile")
            elif outputs_in_tile == output_tiles[tile_index]["outputs"]:
                if tile_index == len(output_tiles) - 1:
                    final_output_cycle = cycles
                    if not post["done"]:
                        protocol_errors.append("done was not high immediately after final output handshake")
                else:
                    if post["state"] != S_LOAD:
                        protocol_errors.append("nonfinal output tile did not return to LOAD")
                    tile_index += 1
                    outputs_in_tile = 0

        if post["error"]:
            protocol_errors.append(f"unexpected RTL error code {post['error_code']}")

        if post["done"]:
            done_cycle = cycles
            done_seen = True
            if not out_fire or not pre["out_last"]:
                protocol_errors.append("done did not follow the final output handshake edge")
            if post["busy"] != 0:
                protocol_errors.append("busy remained high with done")
            if len(seen) != case["M"] * case["N"]:
                protocol_errors.append("done arrived before every real output was accepted")

        previous_a_block = bool(pre["a_valid"] and not pre["a_ready"])
        previous_b_block = bool(pre["b_valid"] and not pre["b_ready"])
        previous_a_offer = (pre["a_valid"], pre["a_data"], pre["a_last"])
        previous_b_offer = (pre["b_valid"], pre["b_data"], pre["b_last"])
        previous_output_stall = bool(pre["out_valid"] and not pre["out_ready"])
        previous_output = tuple(
            pre[key]
            for key in (
                "out_valid", "out_data", "out_m0", "out_n0",
                "out_row", "out_col", "out_last",
            )
        )

    if not done_seen:
        protocol_errors.append(f"watchdog expired after {cycles} post-start cycles")
    else:
        # This edge verifies the one-cycle done pulse but is excluded from timing.
        _, post_done = await driver.cycle(
            m=case["M"], k=case["K"], n=case["N"], out_ready=1
        )
        done_exactly_one_cycle = post_done["done"] == 0 and post_done["state"] == S_IDLE
        if not done_exactly_one_cycle:
            protocol_errors.append("done did not last exactly one cycle before IDLE")

    if a_position != len(a_stream) or b_position != len(b_stream):
        protocol_errors.append("not every required A/B stream element was accepted")
    if pass_index != prediction["K_tile_passes"]:
        protocol_errors.append("observed K-tile pass count differs from the fixed schedule")
    if len(seen) != case["M"] * case["N"] or any(value is None for value in actual):
        protocol_errors.append("missing or duplicate real outputs prevented exact reconstruction")

    expected_state_cycles = {
        "LOAD": prediction["load_cycles"],
        "EXECUTE": prediction["execute_cycles"],
        "DRAIN": prediction["drain_cycles"],
        "WRITEBACK": prediction["writeback_cycles"],
    }
    for state, expected_cycles in expected_state_cycles.items():
        if state_cycles.get(state) != expected_cycles:
            timing_errors.append(
                f"{state}: predicted {expected_cycles}, observed {state_cycles.get(state)}"
            )
    for state in ("IDLE", "DONE", "ERROR"):
        if state_cycles.get(state, 0):
            timing_errors.append(f"unexpected counted {state} cycles: {state_cycles[state]}")

    expected_input_stalls = [
        {"s_A": item["s_A"], "s_B": item["s_B"]}
        for item in prediction["input_stalls"]
    ]
    if observed_input_stalls != expected_input_stalls:
        timing_errors.append(
            f"effective input stalls differ: predicted {expected_input_stalls}, "
            f"observed {observed_input_stalls}"
        )
    if observed_backpressure != prediction["output_backpressure_per_tile"]:
        timing_errors.append(
            f"output backpressure differs: predicted "
            f"{prediction['output_backpressure_per_tile']}, observed {observed_backpressure}"
        )
    if case["ready_low_until_first_valid"] and not ready_low_copy_seen:
        protocol_errors.append("scheduled ready-low WRITEBACK copy cycle did not occur")
    if cycles != prediction["predicted_operation_cycles_after_start"]:
        timing_errors.append(
            f"total: predicted {prediction['predicted_operation_cycles_after_start']}, "
            f"observed {cycles}"
        )
    if done_cycle != final_output_cycle or done_cycle != cycles:
        timing_errors.append(
            f"done/final-handshake edge mismatch: final={final_output_cycle}, "
            f"done={done_cycle}, end={cycles}"
        )

    arithmetic_status = "PASS" if not arithmetic_errors else "FAIL"
    protocol_status = "PASS" if not protocol_errors else "FAIL"
    timing_status = "PASS" if not timing_errors else "FAIL"
    status = (
        "PASS"
        if arithmetic_status == protocol_status == timing_status == "PASS"
        else "FAIL"
    )
    return {
        "name": case["name"],
        "M": case["M"],
        "K": case["K"],
        "N": case["N"],
        "seed": case["seed"],
        "stall_seed": case["stall_seed"],
        "predicted_cycles": prediction["predicted_operation_cycles_after_start"],
        "observed_cycles": cycles,
        "difference": cycles - prediction["predicted_operation_cycles_after_start"],
        "predicted_state_cycles": expected_state_cycles,
        "observed_state_cycles": {
            state: state_cycles.get(state, 0)
            for state in ("LOAD", "EXECUTE", "DRAIN", "WRITEBACK")
        },
        "predicted_input_stalls": expected_input_stalls,
        "observed_input_stalls": observed_input_stalls,
        "predicted_output_backpressure": prediction["output_backpressure_per_tile"],
        "observed_output_backpressure": observed_backpressure,
        "final_output_handshake_cycle": final_output_cycle,
        "done_visible_cycle": done_cycle,
        "done_immediately_after_final_handshake": (
            done_cycle is not None and done_cycle == final_output_cycle
        ),
        "done_exactly_one_cycle": done_exactly_one_cycle,
        "exact_outputs_checked": len(seen),
        "arithmetic_status": arithmetic_status,
        "protocol_status": protocol_status,
        "timing_status": timing_status,
        "arithmetic_errors": arithmetic_errors,
        "protocol_errors": protocol_errors,
        "timing_errors": timing_errors,
        "expected_output": expected,
        "actual_output": actual,
        "status": status,
    }


def artifact_path(suffix):
    return RESULTS / f"{ARTIFACT_PREFIX}_{suffix}"


def write_results(path, rows):
    fields = [
        "name", "M", "K", "N", "seed", "stall_seed",
        "predicted_cycles", "observed_cycles", "difference",
        "arithmetic_status", "protocol_status", "timing_status", "status",
        "exact_outputs_checked", "final_output_handshake_cycle", "done_visible_cycle",
        "done_immediately_after_final_handshake", "done_exactly_one_cycle",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row[field] for field in fields})


def save_details(rows, status, selected_case=None):
    payload = {
        "status": status,
        "configuration": {"R": R, "C": C, "T_K": T_K},
        "measurement": "operation_cycles_after_start",
        "endpoint": "final out_valid && out_ready && out_last rising-edge handshake",
        "done_rule": "done visible immediately after the same edge and exactly one cycle",
        "selected_case": selected_case,
        "case_count": len(rows),
        "directed_cases": sum(not row["name"].startswith("random_") for row in rows),
        "randomized_cases": sum(row["name"].startswith("random_") for row in rows),
        "exact_cycle_matches": sum(
            row["timing_status"] == "PASS" and row["difference"] == 0 for row in rows
        ),
        "exact_outputs_checked": sum(row["exact_outputs_checked"] for row in rows),
        "cases": rows,
    }
    artifact_path("timing_details.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    write_results(artifact_path("timing_results.csv"), rows)


def save_failure(case, result=None, error=None):
    safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", case["name"])
    path = FAILURES / f"{safe_name}.json"
    relative = path.relative_to(ROOT)
    payload = {
        "kind": "timing_case",
        "name": case["name"],
        "case": case,
        "prediction": predict_case(case),
        "result": result,
        "harness_exception": str(error) if error is not None else None,
        "reproduction_command": (
            ".venv/bin/python verification/run_timing_verify.py "
            f"--replay-file {relative}"
        ),
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def selected_cases():
    if REPLAY_FILE:
        payload = json.loads(Path(REPLAY_FILE).read_text(encoding="utf-8"))
        if payload.get("kind") != "timing_case":
            raise ValueError("Only timing_case records support Step 7 replay")
        return [payload["case"]]
    cases = all_cases(BASE_SEED, RANDOM_CASES)
    if SELECTED_CASE:
        cases = [case for case in cases if case["name"] == SELECTED_CASE]
        if len(cases) != 1:
            raise ValueError(f"Unknown or non-unique timing case: {SELECTED_CASE}")
    return cases


def save_inventories(cases):
    save_case_inventory(artifact_path("timing_cases.json"), cases)
    random_rows = [case for case in cases if case["name"].startswith("random_")]
    seed_payload = {
        "base_seed": BASE_SEED,
        "random_case_count": len(random_rows),
        "directed_case_count": len(cases) - len(random_rows),
        "random_dimensions_bounds": {"M": [1, 5], "K": [1, 9], "N": [1, 5]},
        "stall_seed_rule": "case_seed XOR 0x6A6A6A6A",
        "cases": [
            {
                "name": case["name"],
                "seed": case["seed"],
                "stall_seed": case["stall_seed"],
                "M": case["M"],
                "K": case["K"],
                "N": case["N"],
            }
            for case in cases
        ],
    }
    artifact_path("timing_seeds.json").write_text(
        json.dumps(seed_payload, indent=2) + "\n", encoding="utf-8"
    )


async def execute_cases(dut, replay=False):
    clock_task = cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    rows = []
    try:
        driver = TimingDriver(dut)
        cases = selected_cases()
        save_inventories(cases)
        save_details(rows, "IN_PROGRESS", SELECTED_CASE)
        for index, case in enumerate(cases, start=1):
            try:
                result = await run_case(driver, case)
            except Exception as error:
                save_failure(case, result=None, error=error)
                save_details(rows, "FAIL", SELECTED_CASE)
                raise
            rows.append(result)
            if result["status"] != "PASS":
                failure = save_failure(case, result=result)
                save_details(rows, "FAIL", SELECTED_CASE)
                raise AssertionError(
                    f"Step 7 mismatch in {case['name']}: arithmetic={result['arithmetic_status']} "
                    f"protocol={result['protocol_status']} timing={result['timing_status']}; "
                    f"record={failure}"
                )
            save_details(rows, "IN_PROGRESS", SELECTED_CASE)
            print(
                f"TIMING_CASE_PASS {index}/{len(cases)} name={case['name']} "
                f"predicted={result['predicted_cycles']} observed={result['observed_cycles']} "
                f"arithmetic=PASS protocol=PASS"
            )
        save_details(rows, "PASS", SELECTED_CASE)
        directed = sum(not case["name"].startswith("random_") for case in cases)
        randomized = len(cases) - directed
        print(
            f"STEP07_TIMING_PASS directed={directed} randomized={randomized} "
            f"cases={len(cases)} exact_cycles={len(cases)} failures=0"
        )
        if replay:
            print(f"STEP07_REPLAY_PASS case={cases[0]['name']}")
    except Exception:
        save_details(rows, "FAIL", SELECTED_CASE)
        raise
    finally:
        clock_task.cancel()


@cocotb.test(skip=REPLAY_FILE is not None)
async def timing_regression(dut):
    await execute_cases(dut)


@cocotb.test(skip=REPLAY_FILE is None)
async def timing_failure_replay(dut):
    await execute_cases(dut, replay=True)

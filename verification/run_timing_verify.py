#!/usr/bin/env python3
"""Build and run the separate Step 7 small-case exact-cycle regression."""

import argparse
import os
from pathlib import Path
import sys

from cocotb_tools.check_results import get_results
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261202)
    parser.add_argument("--random-cases", type=int, default=20)
    parser.add_argument("--case", help="Run one named directed/randomized timing case")
    parser.add_argument(
        "--replay-file",
        help="Replay one saved Step 7 timing failure JSON",
    )
    args = parser.parse_args()
    if args.case and args.replay_file:
        parser.error("--case and --replay-file are mutually exclusive")
    if args.random_cases < 1 and not args.replay_file:
        parser.error("--random-cases must be at least 1")

    build_dir = ROOT / "build/rtl-timing"
    build_dir.mkdir(parents=True, exist_ok=True)
    if args.replay_file:
        replay_path = Path(args.replay_file).resolve()
        if not replay_path.is_file():
            parser.error(f"replay file does not exist: {replay_path}")
        prefix = "step_07_replay"
        testcase = "timing_failure_replay"
    elif args.case:
        replay_path = None
        prefix = "step_07_selected"
        testcase = "timing_regression"
    else:
        replay_path = None
        prefix = "step_07"
        testcase = "timing_regression"

    results_path = ROOT / f"results/{prefix}_results.xml"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    sources = [
        ROOT / "rtl/mac_pe.sv",
        ROOT / "rtl/systolic_array.sv",
        ROOT / "rtl/mini_npu_top.sv",
    ]
    extra_env = {
        "MINI_NPU_TIMING_BASE_SEED": str(args.seed),
        "MINI_NPU_TIMING_RANDOM_CASES": str(args.random_cases),
        "MINI_NPU_TIMING_ARTIFACT_PREFIX": prefix,
        "PYTHONPATH": str(ROOT)
        + os.pathsep
        + str(ROOT / "verification")
        + os.pathsep
        + os.environ.get("PYTHONPATH", ""),
    }
    if args.case:
        extra_env["MINI_NPU_TIMING_CASE"] = args.case
    if replay_path is not None:
        extra_env["MINI_NPU_TIMING_REPLAY_FILE"] = str(replay_path)

    runner = get_runner("verilator")
    runner.build(
        sources=sources,
        hdl_toplevel="mini_npu_top",
        build_dir=build_dir,
        build_args=["-Wall", "--public-flat-rw"],
        always=False,
        timescale=("1ns", "1ps"),
    )
    results = runner.test(
        test_module="rtl_timing_tests",
        hdl_toplevel="mini_npu_top",
        build_dir=build_dir,
        test_dir=ROOT,
        testcase=testcase,
        seed=args.seed,
        extra_env=extra_env,
        timescale=("1ns", "1ps"),
        results_xml=str(results_path),
    )
    test_count, failure_count = get_results(results)
    print(f"cocotb results XML: {results}")
    print(f"cocotb test report: tests={test_count} failures={failure_count}")
    if test_count < 1 or failure_count:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

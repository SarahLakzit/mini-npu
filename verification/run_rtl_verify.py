#!/usr/bin/env python3
"""Build and run the Step 5 cocotb/Verilator regression."""

import argparse
import os
from pathlib import Path
import sys

from cocotb_tools.check_results import get_results
from cocotb_tools.runner import get_runner

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--random-seed", type=int, default=20261201)
    parser.add_argument("--random-cases", type=int, default=200)
    parser.add_argument(
        "--replay-file",
        help="Replay one saved arithmetic failure JSON instead of the full regression",
    )
    args = parser.parse_args()

    if args.random_cases < 1 and not args.replay_file:
        parser.error("--random-cases must be at least 1")

    build_dir = ROOT / "build/rtl-verify"
    build_dir.mkdir(parents=True, exist_ok=True)
    results_path = ROOT / "results/step_05_results.xml"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    sources = [
        ROOT / "rtl/mac_pe.sv",
        ROOT / "rtl/systolic_array.sv",
        ROOT / "rtl/mini_npu_top.sv",
    ]

    extra_env = {
        "MINI_NPU_RANDOM_BASE_SEED": str(args.random_seed),
        "MINI_NPU_RANDOM_CASES": str(args.random_cases),
        "PYTHONPATH": str(ROOT / "verification")
        + os.pathsep
        + os.environ.get("PYTHONPATH", ""),
    }
    testcase = None
    if args.replay_file:
        replay_path = Path(args.replay_file).resolve()
        if not replay_path.is_file():
            parser.error(f"replay file does not exist: {replay_path}")
        extra_env["MINI_NPU_REPLAY_FILE"] = str(replay_path)
        testcase = "failure_replay"

    runner = get_runner("verilator")
    runner.build(
        sources=sources,
        hdl_toplevel="mini_npu_top",
        build_dir=build_dir,
        build_args=["-Wall"],
        always=False,
        timescale=("1ns", "1ps"),
    )
    results = runner.test(
        test_module="rtl_cocotb_tests",
        hdl_toplevel="mini_npu_top",
        build_dir=build_dir,
        test_dir=ROOT,
        testcase=testcase,
        seed=args.random_seed,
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

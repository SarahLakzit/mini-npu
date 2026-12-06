PYTHON ?= python3
VERILATOR ?= verilator
COCOTB_PYTHON ?= $(CURDIR)/.venv/bin/python
RTL_BUILD_DIR ?= build/rtl-smoke
RTL_TOP := mini_npu_top
RTL_SOURCES := rtl/mac_pe.sv rtl/systolic_array.sv rtl/mini_npu_top.sv
RTL_BINARY := $(RTL_BUILD_DIR)/V$(RTL_TOP)

.PHONY: help test compare-test compare compare-cycles timing-test timing-verify lint rtl-smoke rtl-verify

help:
	@printf '%s\n' \
	  'Mini-NPU: selected calculations, not the complete model.' \
	  'Run Step 2 software-only tests: make test' \
	  'Run Step 6 comparison tests: make compare-test' \
	  'Test and regenerate Step 6 CSVs: make compare' \
	  'Test and generate Step 8 analytical cycle estimates: make compare-cycles' \
	  'Run Step 7 timing-model tests: make timing-test' \
	  'Run Step 7 small-case exact-cycle RTL checks: make timing-verify' \
	  'Lint the Step 4 debug RTL: make lint' \
	  'Run the two small RTL smoke vectors: make rtl-smoke' \
	  'Run the Step 5 cocotb regression: make rtl-verify' \
	  'Primary model: Qwen/Qwen3.8-Flash-Next.' \
	  'Synthesis and layout targets are not implemented.'

test:
	$(PYTHON) -m unittest discover -s verification -p "test_*.py" -v

compare-test:
	$(PYTHON) -m unittest discover -s comparison -p "test_architecture_model.py" -v

compare: compare-test
	$(PYTHON) comparison/architecture_model.py

compare-cycles:
	$(PYTHON) comparison/cycle_estimates.py
	$(PYTHON) -m unittest discover -s comparison -p "test_cycle_estimates.py" -v

timing-test:
	$(PYTHON) -m unittest discover -s timing -p "test_*.py" -v

timing-verify:
	$(COCOTB_PYTHON) verification/run_timing_verify.py

lint:
	$(VERILATOR) --lint-only -Wall --top-module $(RTL_TOP) $(RTL_SOURCES)

$(RTL_BINARY): $(RTL_SOURCES) verification/rtl_smoke.cpp
	mkdir -p $(RTL_BUILD_DIR)
	$(VERILATOR) --cc --exe --build -Wall --top-module $(RTL_TOP) \
	  --Mdir $(RTL_BUILD_DIR) -CFLAGS "-std=c++17" \
	  $(RTL_SOURCES) $(abspath verification/rtl_smoke.cpp)

rtl-smoke: $(RTL_BINARY)
	$(PYTHON) verification/run_rtl_smoke.py --binary $(RTL_BINARY)

rtl-verify:
	$(COCOTB_PYTHON) verification/run_rtl_verify.py

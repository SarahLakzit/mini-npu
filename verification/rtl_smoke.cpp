#include "Vmini_npu_top.h"
#include "verilated.h"

#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

struct TestVector {
    std::string name;
    uint32_t m = 0;
    uint32_t k = 0;
    uint32_t n = 0;
    std::vector<int> a;
    std::vector<int> b;
    std::vector<int32_t> expected;
};

struct Beat {
    int value = 0;
    bool last = false;
};

void require_token(std::istream& input, const std::string& expected) {
    std::string actual;
    if (!(input >> actual) || actual != expected) {
        throw std::runtime_error("Bad vector file: expected token " + expected);
    }
}

std::vector<int> read_values(std::istream& input, std::size_t count,
                             int minimum, int maximum) {
    std::vector<int> values;
    values.reserve(count);
    for (std::size_t i = 0; i < count; ++i) {
        long long value = 0;
        if (!(input >> value) || value < minimum || value > maximum) {
            throw std::runtime_error("Bad or out-of-range integer in vector file");
        }
        values.push_back(static_cast<int>(value));
    }
    return values;
}

std::vector<TestVector> read_vectors(const std::string& path) {
    std::ifstream input(path);
    if (!input) {
        throw std::runtime_error("Cannot open vector file: " + path);
    }

    std::vector<TestVector> vectors;
    std::string token;
    while (input >> token) {
        if (token != "VECTOR") {
            throw std::runtime_error("Bad vector file: expected VECTOR");
        }
        TestVector vector;
        if (!(input >> vector.name >> vector.m >> vector.k >> vector.n) ||
            vector.m == 0 || vector.k == 0 || vector.n == 0) {
            throw std::runtime_error("Bad vector name or dimensions");
        }

        require_token(input, "A");
        vector.a = read_values(input, vector.m * vector.k, -128, 127);
        require_token(input, "B");
        vector.b = read_values(input, vector.k * vector.n, -128, 127);
        require_token(input, "C");
        const auto expected = read_values(
            input, vector.m * vector.n,
            std::numeric_limits<int32_t>::min(), std::numeric_limits<int32_t>::max());
        vector.expected.assign(expected.begin(), expected.end());
        require_token(input, "END");
        vectors.push_back(vector);
    }
    return vectors;
}

std::vector<Beat> make_a_stream(const TestVector& vector) {
    std::vector<Beat> stream;
    for (uint32_t m0 = 0; m0 < vector.m; m0 += 4) {
        for (uint32_t n0 = 0; n0 < vector.n; n0 += 4) {
            (void)n0;  // A is intentionally repeated for each N tile.
            for (uint32_t k0 = 0; k0 < vector.k; k0 += 4) {
                for (uint32_t r = 0; r < 4; ++r) {
                    for (uint32_t t = 0; t < 4; ++t) {
                        const uint32_t row = m0 + r;
                        const uint32_t column = k0 + t;
                        const bool real = row < vector.m && column < vector.k;
                        stream.push_back({
                            real ? vector.a[row * vector.k + column] : 0,
                            r == 3 && t == 3
                        });
                    }
                }
            }
        }
    }
    return stream;
}

std::vector<Beat> make_b_stream(const TestVector& vector) {
    std::vector<Beat> stream;
    for (uint32_t m0 = 0; m0 < vector.m; m0 += 4) {
        (void)m0;  // B is intentionally repeated for each M tile.
        for (uint32_t n0 = 0; n0 < vector.n; n0 += 4) {
            for (uint32_t k0 = 0; k0 < vector.k; k0 += 4) {
                for (uint32_t t = 0; t < 4; ++t) {
                    for (uint32_t c = 0; c < 4; ++c) {
                        const uint32_t row = k0 + t;
                        const uint32_t column = n0 + c;
                        const bool real = row < vector.k && column < vector.n;
                        stream.push_back({
                            real ? vector.b[row * vector.n + column] : 0,
                            t == 3 && c == 3
                        });
                    }
                }
            }
        }
    }
    return stream;
}

class Harness {
public:
    Vmini_npu_top top;
    uint64_t cycles = 0;

    Harness() {
        top.clk = 0;
        top.rst_n = 0;
        top.start = 0;
        top.M = 0;
        top.K = 0;
        top.N = 0;
        top.a_in_valid = 0;
        top.a_in_data = 0;
        top.a_in_last = 0;
        top.b_in_valid = 0;
        top.b_in_data = 0;
        top.b_in_last = 0;
        top.out_ready = 0;
    }

    void rising_edge() {
        top.clk = 0;
        top.eval();
        top.clk = 1;
        top.eval();
        ++cycles;
    }

    void reset() {
        top.rst_n = 0;
        rising_edge();
        rising_edge();
        top.rst_n = 1;
    }
};

struct OutputSnapshot {
    uint32_t data = 0;
    uint32_t m0 = 0;
    uint32_t n0 = 0;
    uint32_t row = 0;
    uint32_t col = 0;
    bool last = false;
};

bool same_output(const OutputSnapshot& a, const OutputSnapshot& b) {
    return a.data == b.data && a.m0 == b.m0 && a.n0 == b.n0 &&
           a.row == b.row && a.col == b.col && a.last == b.last;
}

void run_vector(Harness& harness, const TestVector& vector, bool test_backpressure) {
    const auto a_stream = make_a_stream(vector);
    const auto b_stream = make_b_stream(vector);
    std::size_t a_position = 0;
    std::size_t b_position = 0;
    std::vector<int32_t> actual(vector.m * vector.n, 0);
    std::vector<bool> seen(vector.m * vector.n, false);
    std::size_t accepted_outputs = 0;
    int stall_cycles = 0;
    bool backpressure_complete = false;
    bool previous_stall_valid = false;
    OutputSnapshot previous_stall{};

    harness.reset();
    harness.top.M = vector.m;
    harness.top.K = vector.k;
    harness.top.N = vector.n;
    harness.top.start = 1;
    harness.rising_edge();
    harness.top.start = 0;

    if (!harness.top.busy || harness.top.error || harness.top.done) {
        throw std::runtime_error(vector.name + ": start was not accepted cleanly");
    }

    bool done_seen = false;
    for (int watchdog = 0; watchdog < 2000 && !done_seen; ++watchdog) {
        harness.top.clk = 0;

        const bool a_offered = a_position < a_stream.size();
        const bool b_offered = b_position < b_stream.size();
        harness.top.a_in_valid = a_offered;
        harness.top.b_in_valid = b_offered;
        if (a_offered) {
            harness.top.a_in_data = static_cast<uint8_t>(
                static_cast<int8_t>(a_stream[a_position].value));
            harness.top.a_in_last = a_stream[a_position].last;
        } else {
            harness.top.a_in_data = 0;
            harness.top.a_in_last = 0;
        }
        if (b_offered) {
            harness.top.b_in_data = static_cast<uint8_t>(
                static_cast<int8_t>(b_stream[b_position].value));
            harness.top.b_in_last = b_stream[b_position].last;
        } else {
            harness.top.b_in_data = 0;
            harness.top.b_in_last = 0;
        }

        harness.top.out_ready = 1;
        harness.top.eval();

        if (test_backpressure && !backpressure_complete && harness.top.out_valid) {
            if (stall_cycles < 3) {
                harness.top.out_ready = 0;
                ++stall_cycles;
            } else {
                backpressure_complete = true;
            }
        }
        harness.top.eval();

        OutputSnapshot current{
            harness.top.out_data,
            harness.top.out_m0,
            harness.top.out_n0,
            harness.top.out_row,
            harness.top.out_col,
            static_cast<bool>(harness.top.out_last)
        };
        if (previous_stall_valid) {
            if (!harness.top.out_valid || !same_output(current, previous_stall)) {
                throw std::runtime_error(vector.name + ": output changed under backpressure");
            }
        }
        previous_stall_valid = harness.top.out_valid && !harness.top.out_ready;
        previous_stall = current;

        const bool a_fire = a_offered && harness.top.a_in_ready;
        const bool b_fire = b_offered && harness.top.b_in_ready;
        const bool out_fire = harness.top.out_valid && harness.top.out_ready;

        harness.top.clk = 1;
        harness.top.eval();
        ++harness.cycles;

        if (a_fire) {
            ++a_position;
        }
        if (b_fire) {
            ++b_position;
        }
        if (out_fire) {
            if (current.m0 + current.row >= vector.m ||
                current.n0 + current.col >= vector.n) {
                throw std::runtime_error(vector.name + ": emitted a padded output coordinate");
            }
            const uint32_t row = current.m0 + current.row;
            const uint32_t column = current.n0 + current.col;
            const std::size_t index = row * vector.n + column;
            if (seen[index]) {
                throw std::runtime_error(vector.name + ": duplicate output coordinate");
            }
            seen[index] = true;
            actual[index] = static_cast<int32_t>(current.data);
            ++accepted_outputs;

            const bool should_be_last = accepted_outputs == actual.size();
            if (current.last != should_be_last) {
                throw std::runtime_error(vector.name + ": incorrect out_last marker");
            }
        }

        if (harness.top.error) {
            throw std::runtime_error(
                vector.name + ": unexpected RTL error code " +
                std::to_string(harness.top.error_code));
        }
        if (harness.top.done) {
            done_seen = true;
        }
    }

    if (!done_seen || harness.top.busy) {
        throw std::runtime_error(vector.name + ": timeout or busy remained high with done");
    }
    if (a_position != a_stream.size() || b_position != b_stream.size()) {
        throw std::runtime_error(vector.name + ": done arrived before all inputs were accepted");
    }
    if (accepted_outputs != actual.size()) {
        throw std::runtime_error(vector.name + ": missing output elements");
    }
    if (test_backpressure && (!backpressure_complete || stall_cycles != 3)) {
        throw std::runtime_error(vector.name + ": intended backpressure check did not execute");
    }

    std::cout << "[SHAPE] " << vector.name << ": M=" << vector.m
              << " K=" << vector.k << " N=" << vector.n << '\n';
    for (uint32_t row = 0; row < vector.m; ++row) {
        for (uint32_t column = 0; column < vector.n; ++column) {
            const std::size_t index = row * vector.n + column;
            std::cout << "  C[" << row << "][" << column << "] expected="
                      << vector.expected[index] << " actual=" << actual[index] << '\n';
            if (actual[index] != vector.expected[index]) {
                throw std::runtime_error(vector.name + ": exact result mismatch");
            }
        }
    }

    // done must be a one-cycle pulse.
    harness.top.out_ready = 1;
    harness.rising_edge();
    if (harness.top.done) {
        throw std::runtime_error(vector.name + ": done lasted longer than one cycle");
    }

    std::cout << "[PASS] " << vector.name << ": " << accepted_outputs
              << " exact outputs";
    if (test_backpressure) {
        std::cout << "; first output held stable for 3 stalled cycles";
    }
    std::cout << '\n';
}

}  // namespace

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    if (argc != 2) {
        std::cerr << "Usage: " << argv[0] << " VECTOR_FILE\n";
        return 2;
    }

    try {
        const auto vectors = read_vectors(argv[1]);
        if (vectors.size() != 2) {
            throw std::runtime_error("Step 4 smoke suite requires exactly two vectors");
        }
        Harness harness;
        std::size_t total_outputs = 0;
        for (std::size_t i = 0; i < vectors.size(); ++i) {
            run_vector(harness, vectors[i], i == 0);
            total_outputs += vectors[i].expected.size();
        }
        std::cout << "RTL_SMOKE_PASS vectors=" << vectors.size()
                  << " exact_outputs=" << total_outputs << '\n';
        harness.top.final();
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "RTL_SMOKE_FAIL: " << error.what() << '\n';
        return 1;
    }
}

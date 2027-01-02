# adderforge

[![CI](https://github.com/hugoomez/adderforge/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/hugoomez/adderforge/actions/workflows/ci.yml?query=branch%3Amain)

**Question:** when a neural network on an FPGA applies the same small constant matrix many times, can a long, one-off search find a smaller adder circuit for it than a compiler does in its normal run?

## Why it matters

Some networks designed for the hardware triggers of particle physics experiments run on FPGAs under tight latency and area limits. Their weights are fixed after training, so a matrix-vector product can be built from shifts, additions and subtractions, without multipliers. Shifts are only wiring, so the cost is mostly in the adders. (Subtractors count as adders here.)

Sharing intermediate results reduces the number of adders. Take two outputs:

```
y1 = 3a + 5b
y2 = 7a + 5b
```

Computed separately, with 3a = 4a - a, 7a = 8a - a and 5b = 4b + b, they need 6 adders. With a shared term, 4 are enough:

```
t  = 4b + b - a     (2 adders)
y1 = t + 4a         (1 adder)
y2 = t + 8a         (1 adder)
```

Finding the best sharing is a hard combinatorial problem, and compilers have to use fast heuristics. Some networks apply the same matrix to every input particle, so an adder removed from that matrix is removed from every copy. That may justify a much longer search than a compiler can afford for each matrix.

## Status

Early stage. The repository only contains the pinned environment; there is no search code and there are no results yet.

The hypotheses, metrics and success criteria are fixed in [PROTOCOL.md](PROTOCOL.md), written before any measurement.

## Installation

You need an x86-64 Linux system with a few system packages. On Ubuntu:

```
sudo apt-get install ca-certificates curl git g++
```

You also need [uv](https://docs.astral.sh/uv/), which installs without sudo (open a new shell afterwards so that it is on your `PATH`):

```
curl -LsSf https://astral.sh/uv/0.14.0/install.sh | sh
```

Then, from a clone of this repository:

```
./setup.sh
```

It installs the locked Python dependencies in `.venv/` (uv downloads Python 3.12 if the system does not have it), downloads JEDI-linear at a pinned commit into `external/`, and checks that everything works. It never uses sudo and can be run again at any time. To repeat only the check, run `.venv/bin/python scripts/check_env.py`.

Tested on:

- Ubuntu 24.04 on WSL2, with GCC 13.3
- a clean `ubuntu:24.04` Docker container, with GCC 13.3

## Planned components

1. **Judge:** checks that a circuit computes the intended matrix and measures its cost. It will share no code with the search.
2. **Search:** a C++20 program that tries to improve the adder circuits of repeated matrices.
3. **Alkaid pass:** finds repeated matrices in a design, runs the search on them, and replaces a circuit only if the new one is better.
4. **Heuristic evolution experiment:** uses OpenEvolve to test whether a language model can propose a better search heuristic, compared with simpler methods under the same budget.

## Related work

These projects are the work of other authors. adderforge is independent of them and is not affiliated with CERN.

- **da4ml**, a compiler for multiplier-free neural networks on FPGAs: [code](https://github.com/calad0i/da4ml), [paper](https://doi.org/10.1145/3777387)
- **Alkaid**, its successor: [code](https://github.com/calad0i/alkaid), [paper](https://doi.org/10.48550/arXiv.2610.04808)
- **JEDI-linear**, a jet-tagging network with public weights, and the planned first test case: [code](https://github.com/calad0i/JEDI-linear), [paper](https://doi.org/10.48550/arXiv.2508.15468)

## Development and license

This project is developed with the help of Claude, an AI model by Anthropic. It is licensed under the [Apache License 2.0](LICENSE).

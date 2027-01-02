"""Check that the pinned environment works. Exits with status 1 if anything fails."""

import json
import os
import platform
import subprocess
import sys
import tempfile
import tomllib
from fractions import Fraction
from importlib import metadata
from pathlib import Path
from typing import Any

import fetch_jedi_linear as jedi

ROOT = Path(__file__).resolve().parent.parent
CXX = os.environ.get("CXX", "g++")

# The README example, one row per output: y1 = 3a + 5b, y2 = 7a + 5b.
MATRIX = [[3, 5], [7, 5]]

CPP_SOURCE = r"""
#include <climits>
#include <concepts>
#include <cstdio>
#include <memory>
#include <span>
#include <string_view>

static_assert(__cplusplus >= 202002L);

template <std::integral T>
T sum(std::span<const T> xs) {
    T total = 0;
    for (T x : xs) total += x;
    return total;
}

int main(int argc, char** argv) {
    const std::string_view mode = argc > 1 ? argv[1] : "clean";
    auto xs = std::make_unique<int[]>(4);
    for (int i = 0; i < 4; ++i) xs[i] = i;
    volatile int past_end = 4;
    volatile int big = INT_MAX;
    if (mode == "asan") return xs.get()[past_end];
    if (mode == "ubsan") return (big + argc) == 0;
    std::printf("sum=%d\n", sum(std::span<const int>(xs.get(), 4)));
}
"""

ADDER_WIDTH = 8
ADDER_LUTS = 8  # one LUT per bit; the carry chain does the rest
ADDER_SOURCE = f"""
module adder(input [{ADDER_WIDTH - 1}:0] a, b, output [{ADDER_WIDTH}:0] y);
  assign y = a + b;
endmodule
"""


class CheckError(Exception):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise CheckError(message)


def run(*cmd: str, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        raise CheckError(f"{cmd[0]} not found") from None


def check_versions() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    rows = [("python", platform.python_version(), project["requires-python"])]
    for dependency in project["dependencies"]:
        name, _, pin = dependency.partition("==")
        try:
            found = metadata.version(name)
        except metadata.PackageNotFoundError:
            found = "not installed"
        rows.append((name, found, f"=={pin}"))

    wrong = []
    for name, found, pin in rows:
        wanted = pin.removeprefix("==")
        # "==3.12.*" accepts any patch release; every other pin is exact.
        ok = found.startswith(wanted[:-1]) if wanted.endswith(".*") else found == wanted
        print(f"  {name:<13} {found:<20} pinned {pin}")
        if not ok:
            wrong.append(f"{name} is {found}, pinned {pin}")

    compiler = run(CXX, "--version")
    require(compiler.returncode == 0, f"{CXX} --version failed:\n{compiler.stderr}")
    print(f"  {'C++ compiler':<13} {compiler.stdout.splitlines()[0]} (not pinned)")
    os_release = platform.freedesktop_os_release()
    print(f"  {'system':<13} {os_release['PRETTY_NAME']}, {platform.machine()}")
    require(not wrong, "; ".join(wrong))


def check_jedi_linear() -> None:
    try:
        jedi.verify()
    except jedi.FetchError as e:
        raise CheckError(str(e)) from e
    print(f"  commit  {jedi.COMMIT}")
    print(f"  sha256  {jedi.ARCHIVE_SHA256}  {jedi.ARCHIVE}")


def check_cpp() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        source, binary = Path(tmp, "probe.cpp"), Path(tmp, "probe")
        source.write_text(CPP_SOURCE)
        build = run(
            CXX, "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
            str(source), "-o", str(binary),
        )  # fmt: skip
        require(build.returncode == 0, f"C++20 program does not compile:\n{build.stderr}")

        clean = run(str(binary))
        require(
            clean.returncode == 0 and clean.stdout == "sum=6\n" and not clean.stderr,
            f"correct C++20 program failed:\n{clean.stdout}{clean.stderr}",
        )
        print("  correct program: runs, no reports")

        for mode, expected in (
            ("asan", "AddressSanitizer: heap-buffer-overflow"),
            ("ubsan", "runtime error: signed integer overflow"),
        ):
            bad = run(str(binary), mode)
            require(
                bad.returncode != 0 and expected in bad.stderr,
                f"{mode} missed a deliberate error; expected '{expected}', got "
                f"status {bad.returncode} and:\n{bad.stderr}",
            )
            print(f"  deliberate error caught: {expected}")


def stage_matrix(stage: Any) -> tuple[list[list[Fraction]], int]:
    """Coefficients (outputs x inputs) and adder count of one circuit stage.

    Follows the operations with exact arithmetic instead of trusting the
    library's own `kernel` property. `stage` is Any because neither library has types.
    """
    n_inputs, n_outputs = stage.shape
    values: list[list[Fraction]] = []
    adders = 0
    for op in stage.ops:
        if hasattr(op, "addr"):  # Alkaid
            operands, data = op.addr, op.data[0] if op.data else 0
            source = data
        else:  # da4ml
            operands, data = (op.id0, op.id1), op.data
            source = op.id0
        if op.opcode == -1:  # read an input
            scale = Fraction(2) ** int(stage.inp_shifts[source])
            values.append([scale if i == source else Fraction(0) for i in range(n_inputs)])
        elif op.opcode in (0, 1):  # u + v * 2**data, u - v * 2**data
            u, v = (values[i] for i in operands)
            scale = Fraction(2) ** int(data) * (-1 if op.opcode == 1 else 1)
            values.append([x + scale * y for x, y in zip(u, v, strict=True)])
            adders += 1
        else:
            raise CheckError(f"unexpected opcode {op.opcode} in a linear circuit")

    rows = []
    for j in range(n_outputs):
        index = stage.out_idxs[j]
        scale = Fraction(2) ** int(stage.out_shifts[j]) * (-1 if stage.out_negs[j] else 1)
        rows.append([scale * x for x in values[index]] if index >= 0 else [Fraction(0)] * n_inputs)
    return rows, adders


def check_solvers() -> None:
    import numpy as np
    from alkaid.cmvm import cmvm_solve
    from da4ml.cmvm import solve

    # Both libraries compute x @ kernel: one row per INPUT, one column per output.
    # Ours has one row per output, so they need the transpose. A NumPy transpose is
    # in Fortran order, which both solvers misread without any error: force C order.
    kernel = np.ascontiguousarray(np.array(MATRIX, dtype=np.float32).T)
    require(kernel.flags.c_contiguous, "kernel is not in C order")

    for name, stages in (("da4ml", solve(kernel).solutions), ("Alkaid", cmvm_solve(kernel))):
        total = [[Fraction(int(i == j)) for j in range(2)] for i in range(2)]
        adders = 0
        for stage in stages:  # y = S_n ... S_1 x
            step, count = stage_matrix(stage)
            adders += count
            total = [
                [sum((a * b for a, b in zip(row, col, strict=True)), Fraction(0))
                 for col in zip(*total, strict=True)]
                for row in step
            ]  # fmt: skip
        shown = [[str(x) for x in row] for row in total]
        require(total == MATRIX, f"{name} circuit computes {shown}, expected {MATRIX}")
        print(f"  {name:<7} rebuilt {MATRIX} exactly, {adders} adders")


def check_yosys() -> None:
    yosys = Path(sys.prefix, "bin", "yowasp-yosys")
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "adder.v").write_text(ADDER_SOURCE)
        script = (
            "read_verilog adder.v; "
            "synth_xilinx -family xcup -top adder -flatten -noiopad; "
            "tee -q -o stat.json stat -json"
        )
        result = run(str(yosys), "-q", "-p", script, cwd=tmp)
        require(result.returncode == 0, f"Yosys failed:\n{result.stdout}{result.stderr}")
        cells = json.loads(Path(tmp, "stat.json").read_text())["design"]["num_cells_by_type"]
    luts = sum(count for cell, count in cells.items() if cell.startswith("LUT"))
    require(luts == ADDER_LUTS, f"expected {ADDER_LUTS} LUTs, Yosys gave {luts}: {cells}")
    print(f"  {ADDER_WIDTH}-bit adder: {luts} LUTs (all cells: {cells})")


CHECKS = (
    ("Versions", check_versions),
    ("JEDI-linear", check_jedi_linear),
    ("C++20 with AddressSanitizer and UBSan", check_cpp),
    ("da4ml and Alkaid on the README matrix", check_solvers),
    ("Yosys synthesis for UltraScale+", check_yosys),
)


def main() -> int:
    failed = []
    for title, check in CHECKS:
        print(f"[{title}]", flush=True)
        try:
            check()
        except Exception as e:
            # Report every problem in one run, including unexpected ones.
            detail = str(e) if isinstance(e, CheckError) else f"{type(e).__name__}: {e}"
            print(f"  FAILED: {detail}", flush=True)
            failed.append(title)
        else:
            print("  OK", flush=True)
    if failed:
        print(f"\nENVIRONMENT CHECK FAILED: {', '.join(failed)}")
        return 1
    print("\nENVIRONMENT CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())

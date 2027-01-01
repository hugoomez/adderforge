"""stage_matrix must rebuild what the da4ml and Alkaid circuits really compute."""

from fractions import Fraction

import numpy as np
import pytest
from alkaid.cmvm import cmvm_solve
from check_env import stage_matrix
from da4ml.cmvm import solve

SOLVERS = {
    "da4ml": lambda kernel: list(solve(kernel).solutions),
    "alkaid": lambda kernel: list(cmvm_solve(kernel)),
}

# One row per output. No symmetric matrix: it would hide a transposition.
MATRICES = {
    "readme": [[3, 5], [7, 5]],
    "wide": [[1, 2, 3], [4, 5, 6]],
    "tall_signed": [[-3, 5], [7, -11], [13, 2]],
    "fractional": [[0.5, 3], [1.25, -7]],
    "zero_row": [[0, 0], [3, 1]],
    "zero_column": [[0, 7], [0, -5], [0, 1]],
    "dense": [[23, -9, 14], [-30, 11, 27], [5, 19, -13], [21, 6, 31]],
}


def exact(matrix) -> np.ndarray:
    return np.array([[Fraction(x) for x in row] for row in matrix], dtype=object)


def c_order_kernel(matrix) -> np.ndarray:
    """Transpose to the solvers' layout (one row per input), in C order."""
    return np.ascontiguousarray(np.array(matrix, dtype=np.float32).T)


def circuit_matrix(stages) -> np.ndarray:
    """Matrix of a whole circuit: y = S_n ... S_1 x."""
    total = exact(stage_matrix(stages[0])[0])
    for stage in stages[1:]:
        total = exact(stage_matrix(stage)[0]) @ total
    return total


@pytest.fixture(params=SOLVERS.values(), ids=SOLVERS.keys())
def solver(request):
    return request.param


@pytest.mark.parametrize("matrix", MATRICES.values(), ids=MATRICES.keys())
def test_rebuilds_the_solved_matrix(solver, matrix):
    stages = solver(c_order_kernel(matrix))
    np.testing.assert_array_equal(circuit_matrix(stages), exact(matrix))


def damaged_circuits(stages):
    """Yield copies of a circuit, each with one adder changed."""
    for s, stage in enumerate(stages):
        for i, op in enumerate(stage.ops):
            if op.opcode not in (0, 1):
                continue
            shift = (op.data[0] + 1,) if isinstance(op.data, tuple) else op.data + 1
            for label, change in (("sign", {"opcode": 1 - op.opcode}), ("shift", {"data": shift})):
                ops = [*stage.ops[:i], op._replace(**change), *stage.ops[i + 1 :]]
                damaged = [*stages[:s], stage._replace(ops=ops), *stages[s + 1 :]]
                yield f"stage {s}, op {i}, {label}", damaged


@pytest.mark.parametrize("name", ["readme", "dense"])
def test_detects_every_damaged_adder(solver, name):
    matrix = MATRICES[name]
    damaged = list(damaged_circuits(solver(c_order_kernel(matrix))))
    assert damaged, "the circuit has no adders to damage"
    missed = [label for label, stages in damaged if (circuit_matrix(stages) == exact(matrix)).all()]
    assert not missed


@pytest.mark.parametrize("layout", ["fortran", "strided"])
def test_solvers_misread_arrays_not_in_c_order(solver, layout):
    """Known bug in the pinned da4ml and Alkaid, not behaviour we want.

    They read the buffer as if it were C-ordered and give no error. If this fails
    after an upgrade, the bug may be fixed: update CLAUDE.md and check_solvers too.
    """
    kernel = c_order_kernel([[3, 5], [7, 5]])
    if layout == "fortran":
        bad = np.asfortranarray(kernel)
        misread = [[3, 7], [5, 5]]
    else:
        backing = np.zeros((4, 4), dtype=np.float32)
        backing[::2, ::2] = kernel
        bad = backing[::2, ::2]
        misread = [[3, 7], [0, 0]]  # the first 4 values of the buffer: 3, 0, 7, 0
    np.testing.assert_array_equal(bad, kernel)  # same values, only the layout differs
    assert not bad.flags.c_contiguous

    np.testing.assert_array_equal(circuit_matrix(solver(bad)), exact(misread))

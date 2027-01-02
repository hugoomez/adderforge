# adderforge

## Commands

- `scripts/check.sh`: fast checks (private files, ruff, mypy, pytest), no network. Run it before every commit. A Stop hook also runs it and does not let you finish while it fails.
- `.venv/bin/pytest tests/test_stage_matrix.py::test_rebuilds_the_solved_matrix`: one test. Add `-k "dense and alkaid"` to pick cases.
- `.venv/bin/ruff format && .venv/bin/ruff check --fix`: fix formatting and simple lint errors.
- `./setup.sh`: full environment check, slower. Run it after changing dependencies or the scripts it uses.

## Matrix convention

- Our matrices have one row per **output**. da4ml and Alkaid compute `x @ kernel`: one row per **input**. Transpose at the boundary.
- Both solvers silently misread arrays that are not in C order, and a NumPy transpose is not. Always pass `np.ascontiguousarray(matrix.T)`.
- Never trust a circuit because the solver returned it: rebuild its matrix and compare it exactly.

## Dependencies

- Versions are pinned on purpose. Do not change them unless the task is to change them.
- HGQ2 must not be added here: it needs `quantizers>=2.1`, while alkaid and da4ml need `quantizers<2`. Training gets its own environment.

## Results

- Never write a result figure by hand, in documents, code or pull requests. Every figure is generated from files in `results/`.

## Workflow

- One step, one branch, one pull request. Never merge a pull request and never push to `main`: the user does that.
- `notes/` is private. Never add it to git, and never quote it in code, commits or pull requests.
- `external/` is third-party code, downloaded by `scripts/fetch_jedi_linear.py`. Never edit it.
- The repository is in English.

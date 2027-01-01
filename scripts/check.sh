#!/usr/bin/env bash
# Fast checks: private files, ruff, mypy and pytest. Runs them all, never uses the network.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

for tool in ruff mypy pytest; do
    if [[ ! -x .venv/bin/$tool ]]; then
        echo "ERROR: .venv/bin/$tool is missing. Run ./setup.sh first." >&2
        exit 1
    fi
done

failed=()

echo "==> No files from notes/ or external/ in git"
if ! tracked=$(git ls-files -- notes external); then
    failed+=("git ls-files")
elif [[ -n $tracked ]]; then
    printf 'ERROR: git tracks files that must stay out of the repository:\n%s\n' "$tracked" >&2
    echo "Untrack them, keeping them on disk, with: git rm -r --cached <path>" >&2
    failed+=("tracked files")
fi

echo "==> ruff format"
.venv/bin/ruff format --check || failed+=("ruff format")

echo "==> ruff lint"
.venv/bin/ruff check || failed+=("ruff lint")

echo "==> mypy"
.venv/bin/mypy || failed+=("mypy")

echo "==> pytest"
.venv/bin/pytest -q || failed+=("pytest")

if ((${#failed[@]})); then
    printf -v list '%s, ' "${failed[@]}"
    echo "CHECKS FAILED: ${list%, }" >&2
    exit 1
fi
echo "ALL CHECKS PASSED in ${SECONDS} s"

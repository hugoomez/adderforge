#!/usr/bin/env bash
# Set up and check the whole environment. Safe to run again. Never uses sudo.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

missing=()
command -v git >/dev/null || missing+=(git)
command -v g++ >/dev/null || missing+=(g++)
[[ -e /etc/ssl/certs/ca-certificates.crt ]] || missing+=(ca-certificates)
if ((${#missing[@]})); then
    fail "missing system packages: ${missing[*]}
On Ubuntu, install them with: sudo apt-get install ${missing[*]}"
fi
command -v uv >/dev/null || fail "uv is not on PATH.
See the Installation section of README.md for how to install it (no sudo needed)."

echo "==> Python dependencies"
uv sync --locked

# YoWASP compiles Yosys to native code on first use, which takes a while and is
# then cached. Do it during the download.
echo "==> JEDI-linear, and first-use compilation of Yosys"
.venv/bin/python scripts/fetch_jedi_linear.py &
fetch=$!
yosys_status=0
.venv/bin/yowasp-yosys -V || yosys_status=$?
wait "$fetch" || fail "could not get JEDI-linear (see the message above)."
((yosys_status == 0)) || fail "yowasp-yosys does not run (see the message above)."

echo "==> Environment check"
.venv/bin/python scripts/check_env.py
echo "Done in ${SECONDS} s."

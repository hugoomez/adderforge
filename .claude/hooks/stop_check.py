"""Stop hook: Claude cannot finish while scripts/check.sh fails.

- Skips the check if no file has changed since the last time it passed here.
- Blocks at most MAX_BLOCKS times in a row, then lets Claude stop and warns the
  user, so a failure that Claude cannot fix does not become an endless loop.

Blocking is done with JSON and exit code 0, not exit code 2: on Stop, Claude Code
ignores exit code 2 when stderr contains "No such file", as failed tests often do.
"""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

MAX_BLOCKS = 5
TIMEOUT = 60  # seconds; below the hook's own timeout, which would let Claude stop
MAX_OUTPUT = 6000  # characters; Claude Code caps hook messages at 10,000


def git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True).stdout


def find_root(cwd: str) -> Path:
    """The checkout Claude is working in: a worktree of this project, or the project."""
    project = Path(__file__).resolve().parents[2]
    try:
        root = Path(os.fsdecode(git(Path(cwd), "rev-parse", "--show-toplevel")).strip())
    except (subprocess.CalledProcessError, OSError):
        return project
    # external/ contains other repositories, which have no check of their own.
    return root if (root / "scripts" / "check.sh").is_file() else project


def fingerprint(root: Path) -> str:
    """Hash of all that the check depends on: files not ignored, and forbidden tracked ones."""
    digest = hashlib.sha256()
    names = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for name in sorted(set(names.split(b"\0")) - {b""}):
        path = root / os.fsdecode(name)
        digest.update(name + b"\0")
        if path.is_file():
            digest.update(b"x" if os.access(path, os.X_OK) else b"-")
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    digest.update(b"tracked\0" + git(root, "ls-files", "-z", "--", "notes", "external"))
    return digest.hexdigest()


def run_check(root: Path) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            [str(root / "scripts" / "check.sh")],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return False, f"scripts/check.sh took more than {TIMEOUT} s"
    except OSError as e:
        return False, f"scripts/check.sh could not run: {e}"
    return result.returncode == 0, result.stdout


def main() -> None:
    event = json.load(sys.stdin)
    root = find_root(event["cwd"])
    # Kept inside the git directory: never committed, and separate for each worktree.
    state = Path(os.fsdecode(git(root, "rev-parse", "--absolute-git-dir")).strip(), "stop-check")
    state.mkdir(exist_ok=True)
    passed = state / "passed"
    blocks = state / f"blocks-{event['session_id']}"

    current = fingerprint(root)
    if passed.is_file() and passed.read_text() == current:
        blocks.unlink(missing_ok=True)
        return

    ok, output = run_check(root)
    if ok:
        passed.write_text(current)
        blocks.unlink(missing_ok=True)
        return

    # stop_hook_active is false on the first stop after a user message: count from zero.
    count = int(blocks.read_text()) if event["stop_hook_active"] and blocks.is_file() else 0
    if count >= MAX_BLOCKS:
        blocks.unlink()
        warning = f"scripts/check.sh STILL FAILS after {count} blocked attempts to finish."
        print(json.dumps({"systemMessage": f"{warning}\n{output[-MAX_OUTPUT:]}"}))
        return
    blocks.write_text(str(count + 1))
    reason = (
        f"scripts/check.sh fails, so this work is not finished (block {count + 1} of "
        f"{MAX_BLOCKS}). Fix the cause; do not weaken the checks. If you cannot fix it, "
        f"say so clearly to the user.\n\n{output[-MAX_OUTPUT:]}"
    )
    print(json.dumps({"decision": "block", "reason": reason}))


if __name__ == "__main__":
    main()

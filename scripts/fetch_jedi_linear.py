"""Download JEDI-linear at a pinned commit into external/ (ignored by git)."""

import hashlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

URL = "https://github.com/calad0i/JEDI-linear"
COMMIT = "48032802068bf1e4878b5b119a6e8a87512c733e"
ARCHIVE = "official_models.tar.gz"
ARCHIVE_SHA256 = "c4b5d8a6d11db254caa4b814320995421ab8e5d1cbc3dd21eb98a5cf3b770a7b"
ATTEMPTS = 3
DEST = Path(__file__).resolve().parent.parent / "external" / "JEDI-linear"


class FetchError(Exception):
    pass


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise FetchError(f"git {' '.join(args)} failed in {repo}:\n{result.stderr.strip()}")
    return result.stdout.strip()


def verify(repo: Path = DEST) -> None:
    """Raise FetchError unless repo is the pinned commit with the expected archive."""
    if not (repo / ".git").is_dir():
        raise FetchError(f"{repo} is not a JEDI-linear checkout")
    head = git(repo, "rev-parse", "HEAD")
    if head != COMMIT:
        raise FetchError(f"JEDI-linear is at commit {head}, expected {COMMIT}")
    archive = repo / ARCHIVE
    if not archive.is_file():
        raise FetchError(f"{archive} is missing")
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != ARCHIVE_SHA256:
        raise FetchError(f"SHA-256 of {ARCHIVE} is {digest}, expected {ARCHIVE_SHA256}")
    changes = git(repo, "status", "--porcelain", "--untracked-files=no")
    if changes:
        raise FetchError(f"tracked files in {repo} were modified:\n{changes}")


def download(repo: Path) -> None:
    """Fetch the pinned commit, giving up on a stalled connection instead of hanging."""
    # Abort when slower than 1 kB/s for 20 s.
    stall = ("-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=20")
    for attempt in range(1, ATTEMPTS + 1):
        try:
            git(repo, *stall, "fetch", "--quiet", "--depth", "1", "origin", COMMIT)
            return
        except FetchError as e:
            if attempt == ATTEMPTS:
                raise
            print(f"{e}\nDownload attempt {attempt} of {ATTEMPTS} failed, retrying", flush=True)
            time.sleep(2 * attempt)


def fetch() -> None:
    if DEST.exists():
        try:
            verify()
        except FetchError as e:
            # It may hold someone's work, so never delete it here.
            raise FetchError(f"{e}\nMove or delete {DEST} and run this again.") from e
        print(f"JEDI-linear already present at {COMMIT[:12]}, SHA-256 OK")
        return
    DEST.parent.mkdir(exist_ok=True)
    # Verify in a temporary directory first, so an interrupted download never
    # leaves a broken checkout at DEST.
    with tempfile.TemporaryDirectory(dir=DEST.parent, prefix=".fetch-") as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()
        git(repo, "init", "--quiet")
        git(repo, "remote", "add", "origin", URL)
        print("Downloading JEDI-linear (about 40 MB)", flush=True)
        download(repo)
        git(repo, "-c", "advice.detachedHead=false", "checkout", "--quiet", COMMIT)
        verify(repo)
        repo.rename(DEST)
    print(f"JEDI-linear downloaded at {COMMIT[:12]}, SHA-256 OK")


if __name__ == "__main__":
    try:
        fetch()
    except FetchError as e:
        sys.exit(f"ERROR: {e}")

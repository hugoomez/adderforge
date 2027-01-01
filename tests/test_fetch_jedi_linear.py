"""verify() against small temporary repositories. Nothing is downloaded."""

import hashlib
import subprocess

import fetch_jedi_linear as jedi
import pytest


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository that verify() accepts, with the pins pointing at it."""
    # Keep the developer's git configuration (signing, hooks) out of the test.
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.invalid")

    repo = tmp_path / "repo"
    repo.mkdir()
    archive = b"fake model archive"
    (repo / jedi.ARCHIVE).write_bytes(archive)
    (repo / "model.py").write_text("x = 1\n")
    git(repo, "init", "--quiet")
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "pinned")
    monkeypatch.setattr(jedi, "COMMIT", jedi.git(repo, "rev-parse", "HEAD"))
    monkeypatch.setattr(jedi, "ARCHIVE_SHA256", hashlib.sha256(archive).hexdigest())
    jedi.verify(repo)  # every rejection below starts from a repository that passes
    return repo


def test_rejects_another_commit(repo):
    git(repo, "commit", "--quiet", "--allow-empty", "-m", "another")
    with pytest.raises(jedi.FetchError, match="is at commit"):
        jedi.verify(repo)


def test_rejects_another_archive_hash(repo, monkeypatch):
    # The checkout is clean, so only the hash comparison can reject it.
    monkeypatch.setattr(jedi, "ARCHIVE_SHA256", "0" * 64)
    with pytest.raises(jedi.FetchError, match="SHA-256"):
        jedi.verify(repo)


def test_rejects_a_modified_file(repo):
    (repo / "model.py").write_text("x = 2\n")
    with pytest.raises(jedi.FetchError, match=r"were modified:\n.*model\.py"):
        jedi.verify(repo)

import subprocess
import sys

import pytest

from scripts import feedback


def put(root, path, text=""):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return path


def test_mixed_selection(tmp_path):
    module = put(tmp_path, "src/openremaster/cache.py")
    direct = put(tmp_path, "tests/test_cache.py")
    other = put(tmp_path, "tests/test_reader.py", "from openremaster.cache import A")
    edited = put(tmp_path, "tests/test_z.py")
    put(tmp_path, "tests/test_other.py")
    dev = put(tmp_path, "development/glca/sample.py")
    assert feedback.select([module, edited, dev], tmp_path)[:2] == ([direct, other, edited], True)
    assert feedback.select([dev], tmp_path)[:2] == ([], True)


@pytest.mark.parametrize("path", [None, "tests/test_gone.py", "pyproject.toml",
                                  "src/openremaster/unmapped.py", "src/openremaster/__init__.py"])
def test_full_fallback(tmp_path, path):
    if path and "gone" not in path:
        put(tmp_path, path)
    assert feedback.select([path] if path else [], tmp_path)[:2] == (["tests"], True)


def test_git_diff_includes_both_sides_and_new_files(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ROOT", tmp_path)

    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)

    git("init")
    put(tmp_path, "old", "abc")
    put(tmp_path, "tracked", "a")
    git("add", ".")
    git("-c", "user.name=Tests", "-c", "user.email=t@example.invalid", "commit", "-m", "base")
    git("mv", "old", "new")
    put(tmp_path, "tracked", "b")
    put(tmp_path, "with space")
    assert feedback.changes("HEAD")[1] == ["new", "old", "tracked", "with space"]


@pytest.mark.parametrize("codes", [(1, 0), (0, 1), (0, 0)])
def test_verify_always_runs_both(tmp_path, monkeypatch, codes):
    monkeypatch.setattr(feedback, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["feedback", "verify"])
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return codes[len(calls) - 1]

    monkeypatch.setattr(subprocess, "call", run)
    assert feedback.main() == int(any(codes))
    assert calls[0][-1] == "tests"
    assert "scripts/development_acceptance.py" in calls[1]

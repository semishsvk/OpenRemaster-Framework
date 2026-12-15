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


@pytest.mark.parametrize("codes", [(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0)])
def test_verify_always_runs_all(tmp_path, monkeypatch, codes):
    monkeypatch.setattr(feedback, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["feedback", "verify", "--jobs", "1"])
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return codes[len(calls) - 1]

    monkeypatch.setattr(subprocess, "call", run)
    assert feedback.main() == int(any(codes))
    assert calls[0][-1] == "tests"
    assert "scripts/development_acceptance.py" in calls[1]
    assert calls[2][-1] == feedback.GODOT
    assert len(calls) == 3

def test_parallel_checks_overlap_and_failure_is_retained(tmp_path, monkeypatch):
    from threading import Barrier
    import json
    barrier = Barrier(3)
    monkeypatch.setattr(feedback, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["feedback", "verify", "--jobs", "3"])

    def run(command, **kwargs):
        barrier.wait(timeout=5)
        return int(command[-1] == feedback.GODOT)

    monkeypatch.setattr(subprocess, "call", run)
    assert feedback.main() == 1
    summary = json.loads(next(tmp_path.rglob("summary.json")).read_text())
    assert [row["exit_code"] for row in summary["runs"]] == [0, 0, 1]


def test_module_scope():
    from scripts.module_worktrees import MODULES, owned
    for name in MODULES:
        assert not owned(name, "scripts/feedback.py")
        assert not owned(name, "src/openremaster/naming.py.bak")
    assert owned("naming", "tests/test_naming_cli_scopes.py")
    assert not owned("trust", "development/glca/tests/test_one.py")


def test_godot_fast_only(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ROOT", tmp_path)
    path = put(tmp_path, feedback.GODOT + "/test_example.py")
    monkeypatch.setattr(feedback, "changes", lambda base: ("abc", [path]))
    monkeypatch.setattr(sys, "argv", ["feedback", "fast"])
    calls = []
    monkeypatch.setattr(subprocess, "call", lambda command, **kw: calls.append(command) or 0)
    assert feedback.main() == 0
    assert len(calls) == 1 and calls[0][-1] == feedback.GODOT

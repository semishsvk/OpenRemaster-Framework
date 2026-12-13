"""Create independent module worktrees and check their committed scope before merging."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    "glca": ("development/glca/",),
    "trust": ("development/dual_trust/",),
    "workflow": ("development/workflow/",),
    "studio": ("development/studio_d7/",),
    "godot": ("development/native_worker/godot_candidate/",),
    "naming": ("src/openremaster/naming.py", "tests/test_naming_", "examples/naming/",
               "docs/naming-harmonization.md"),
}


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd).decode("utf-8").strip()


def owned(module, path):
    return any(path.startswith(prefix) if prefix.endswith(("/", "_")) else path == prefix
               for prefix in MODULES[module])


def clean(folder):
    if git("status", "--porcelain", "--untracked-files=all", cwd=folder):
        raise SystemExit(f"Commit or isolate pending changes in {folder}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "check"])
    parser.add_argument("modules", nargs="+", choices=sorted(MODULES))
    args = parser.parse_args()
    if len(set(args.modules)) != len(args.modules):
        parser.error("Choose each module once")
    clean(ROOT)
    base = git("rev-parse", "HEAD")
    for module in args.modules:
        branch = "module/" + module
        folder = ROOT.parent / ("mod-" + module)
        if args.action == "start":
            git("worktree", "add", "-b", branch, str(folder), base)
            print(module, base, folder)
            continue
        if git("branch", "--show-current", cwd=folder) != branch:
            raise SystemExit(f"Unexpected branch in {folder}")
        clean(folder)
        tip = git("rev-parse", "refs/heads/" + branch)
        if git("rev-parse", "HEAD", cwd=folder) != tip:
            raise SystemExit("Worktree tip mismatch")
        if git("merge-base", base, tip) != base:
            raise SystemExit(f"Integrate current base into {branch} and retest")
        names = subprocess.check_output(
            ["git", "diff", "--name-only", "--no-renames", "-z", base, tip], cwd=ROOT
        ).decode("utf-8").split("\0")[:-1]
        outside = [name for name in names if not owned(module, name)]
        if outside:
            raise SystemExit(f"Shared review required for {outside!r}")
        print(branch, tip, len(names), "changed paths within module")


if __name__ == "__main__":
    main()

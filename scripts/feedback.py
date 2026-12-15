"""Local feedback only. Never substitutes for integration or release checks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DEV = ("development/glca/", "development/dual_trust/", "development/workflow/")
GODOT = "development/native_worker/godot_candidate"


def changes(base):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    revision = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").strip().decode()
    tracked = git("diff", "--no-renames", "--name-only", "-z", revision, "--")
    extra = git("ls-files", "-z", "--others", "--exclude-standard")
    return revision, sorted({os.fsdecode(p) for p in (tracked + extra).split(b"\0") if p})


def select(paths, root=ROOT):
    """Return Core targets, whether to run portable acceptance, and the reason."""
    full = (["tests"], True)
    if not paths:
        return *full, "no local diff"
    targets = set()
    modules = set()
    portable = False
    for path in paths:
        if not (root / path).is_file():
            return *full, "deleted or missing path"
        if path.startswith(DEV):
            portable = True
        elif re.fullmatch(r"tests/test_\w+\.py", path):
            targets.add(path)
        elif re.fullmatch(r"src/openremaster/[a-z]\w*\.py", path):
            modules.add(Path(path).stem)
        else:
            return *full, "shared or unmapped path"
    if modules:
        # Scan each test once, even when several modules changed.
        pattern = re.compile(r"\b(?:" + "|".join(sorted(modules)) + r")\b")
        missing = modules.copy()
        for test in (root / "tests").glob("test_*.py"):
            hits = pattern.findall(test.read_text(encoding="utf-8"))
            if hits or test.stem[5:] in modules:
                targets.add(test.relative_to(root).as_posix())
                missing.difference_update(hits)
                missing.discard(test.stem[5:])
        if missing:
            return *full, "no matching test for " + ", ".join(sorted(missing))
    return sorted(targets), portable, "focused feedback only"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["fast", "verify"])
    parser.add_argument("--base", default="HEAD", help="fast diff base, including local edits")
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    if args.mode == "verify":
        targets, portable, reason = ["tests"], True, "Core, portable development and Godot source"
        revision, paths = None, None
    else:
        revision, paths = changes(args.base)
        other = [p for p in paths if not p.startswith(GODOT + "/") or not (ROOT / p).is_file()]
        if paths and not other:
            targets, portable, reason = [], False, "Godot source only"
        else:
            targets, portable, reason = select(other)
    folder = ROOT / "artifacts" / "feedback"
    folder.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=folder))
    print(reason, out, flush=True)
    checks = []
    if targets:
        checks.append(("core", ["-m", "pytest", "-q", "-rs", "--durations=5", *targets]))
    if portable:
        checks.append(("development", ["scripts/development_acceptance.py", "--out", str(out / "dev")]))
    if targets == ["tests"] or any(p.startswith(GODOT + "/") for p in paths or []):
        checks.append(("godot", ["-m", "pytest", "-q", "-rs", GODOT]))

    def run(check):
        name, command = check
        start = time.perf_counter()
        log = out / (name + ".log")
        with log.open("wb") as stream:
            code = subprocess.call([sys.executable, "-B", *command], cwd=ROOT,
                                   stdout=stream, stderr=subprocess.STDOUT)
        elapsed = round(time.perf_counter() - start, 3)
        return dict(name=name, exit_code=code, seconds=elapsed, log=log.name)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        runs = list(pool.map(run, checks))
    for row in runs:
        name, code, elapsed, log = row["name"], row["exit_code"], row["seconds"], out / row["log"]
        print(name, code, elapsed, "s", log, flush=True)
        if code or name == "core":
            print(log.read_text(errors="replace")[-1800:])
    result = dict(mode=args.mode, base=revision, changed=paths, reason=reason,
                  core_targets=targets, runs=runs, production_go=False)
    (out / "summary.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return int(any(row["exit_code"] for row in runs))


if __name__ == "__main__":
    raise SystemExit(main())

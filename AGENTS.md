# OpenRemaster consolidated development candidate

Single coordination context: OpenRemaster — Master Development, thread `01a1734c-aca7-7d03-8a77-1168008db312`.

Read `docs/master-development/COORDINATION.md` and `MASTER_DEVELOPMENT_STATE.json` before implementation. Preserve existing Core, historical code vault, R01–R14 priorities and source-specific acceptance boundaries. The `development/` tree is an isolated integration candidate, not a production or canonical game baseline.

Reuse K003, owner admission, writer leases, Resource Governor, ORION proposals and evidence stores. Do not add a competing execution scheduler. One writer per project; at most three heavy tasks; original corpora read-only; GAME/LIGHT and shared HomePC GUI constraints apply. An idle thread is not lease release.

Remain inside the sandbox. Do not request elevated privileges, disable sandboxing or change system security settings. A Windows 1314 symlink setup failure is an explicit environment SKIP, never a security PASS. Keep the real symlink rejection test and separately label simulated branch evidence.

DEVELOPMENT workers have no production signing or publication authority. Missing or contradictory trust evidence means HOLD/REJECT. Production activation requires independent validation and separate explicit user approval.

Run `python -B scripts/development_acceptance.py --out <fresh-dir>` for portable source/synthetic tests and the existing Core pytest suite with its pinned test dependencies. Never execute historical recovered launchers as part of generic test discovery. No original-game runtime, native GUI or production trust is implied by source tests.

## Local feedback

Install once in the project virtual environment with
`python -m pip install -r scripts/requirements-core.txt`. During editing, run
`python -B scripts/feedback.py fast` from the repository root. This compares
the working tree with HEAD, including staged and non-ignored untracked files.
Use `--base <commit>` to include earlier commits since a known branch point.
For Core modules it selects same-name tests and tests mentioning the module
by name. Indirect consumers can be missed. Changes in GLCA, Dual Trust or
workflow run the whole portable suite. Empty, deleted or unmapped changes
fall back to all three suites. Use the existing component checks for other areas.

Before integration run `python -B scripts/feedback.py verify` once on the final
tree. This runs Core, portable development and isolated Godot source tests regardless of earlier results.
Inspect skips, timings, logs and summary.json under artifacts/feedback/<run>/.
Keep all component, CI, native and independent acceptance requirements.
Never promote a focused result to acceptance. Reuse download caches only,
never previous test outcomes. Report the working feature, remaining blocker
and the run directory together instead of duplicating logs.

## Independent module edits

From the clean integration checkout use `python -B scripts/module_worktrees.py start glca godot`
once. Reuse existing sibling mod-glca and mod-godot worktrees when present.
Each module has its own branch and writer. Shared contracts and CI stay with
the integrator. Worktrees grant no dispatch rights or additional heavy slots.
Run fast in each worktree while editing, then commit there. From integration,
run `python -B scripts/module_worktrees.py check glca godot` on the same base.
Review each printed commit and merge those exact SHAs sequentially into a
local candidate. If the base changed, reconcile and retest first. Check only
validates path ownership. Test cross-module behavior on the combined tree.
Use verify once after merging. Default two concurrent source suites, --jobs 1
for serial execution, --jobs 3 only with capacity. Keep independent Phase 2
repeatability runs. Run scripts/validate_code_vault.py with history available.
The resource review --out command checks source integrity before and after
testing, so do not prefix it with a separate --verify-only on the same tree.

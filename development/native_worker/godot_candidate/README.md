# Isolated Windows Godot DEV source candidate

This source overlay extends the existing DEV broker and queue. It is not an installed or commissioned worker. Existing consumer HOLD behavior and owner/resource admission, single writer, GAME/LIGHT and maximum three heavy executions remain required.

The Godot adapter and export child include the current reviewed environment, local-drive, source integrity and input read controls. They reject observed network/device/reparse paths, file replacements during verified reads, changed staged sources and oversized recipes. Pre-export checks do not retain Native file pins or prove immutable runtime custody through execution. Missing authority, audit, configuration or admission remains HOLD; there is no fallback or permission grant.

Saved export verification now binds the canonical artifact record to the on-disk manifest and rejects GUI or signing claims outside this profile. Reopening a saved result also checks the frozen plan digest and both retained logs against the worker record, with a combined 64 MiB limit. When the pinned input differs in formatting from the canonical recipe, the stage retains godot-plan.original.json for byte and content checks. Older stages missing that required copy remain on hold. Missing or changed evidence puts the result on hold without a new export. The complete current private controller/audit/Native review collection is separate and is not included here. The historical Rust/PowerShell/broker/host consumers are not silently upgraded or activated.

Local qualification and exact file integrity are recorded in PROVENANCE.json. Tests use synthetic data and modeled processes/authority; no actual Godot export, Native compilation, installation, live binding is claimed. Existing qualified Python/pytest dependencies are required. No game corpus, real project manifest, operational configuration/receipt, credentials, private identity, signing key or dependency cache is included.

Production signing, publishing, promotion, fallback, automatic retry and activation are not authorized by this source package. Source tests and digests do not establish release trust.

## Check inputs without starting an export

On Windows run `python -I -S -B godot_build.py --check-inputs "C:\path\to\worker" --plan-sha256 <trusted-digest>`.
Supply the absolute directory containing GODOT-BUILD-PLAN.json and its independently
pinned lowercase SHA-256. The command checks the recipe, source files, engine and
template hashes and Windows preset policy. It prints JSON and exits 0 for
INPUTS_VERIFIED_ONLY or 2 for HOLD. It does not create a stage, launch Godot or
grant admission. Execution repeats validation against staged inputs.

"""Read-only bounded model diagnostics. Run with python -B -m glca.inspect_model."""
import argparse
import json
from pathlib import Path

from .core import Hold, require
from .transitions import expand_action_model
from .witness import verify_model_witness

MAX_INPUT = 4 * 1024 * 1024


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def inspect(bundle):
    require(type(bundle) is dict and set(bundle) == {"initial", "model", "corpus"}, "BUNDLE_SCHEMA")
    initial, model, corpus = (bundle[k] for k in ("initial", "model", "corpus"))
    result = expand_action_model(initial, model, corpus)
    report = {key: result[key] for key in (
        "project", "model_digest", "source_manifest_digest", "initial_state",
        "scope", "enumeration_complete", "truncated", "dead_end_witness",
        "alternative_route", "original_game_validated", "may_dispatch", "may_release")}
    report.update(status="STATIC_CANDIDATE" if result["enumeration_complete"] else "HOLD",
                  states=len(result["states"]), transitions=len(result["transitions"]),
                  unknown_count=len(result["unknowns"]), unknowns=result["unknowns"][:10],
                  success_states=len(result["success_candidates"]))
    route = report["alternative_route"]
    if route:
        witness = {key: result[key] for key in (
            "project", "model_digest", "source_manifest_digest", "initial_state")}
        witness.update(schema="OpenRemaster.RLR.ModelWitness.v1",
                       steps=route["steps"], final_state=route["final_state"], ending_id=route["ending_id"])
        report["route_check"] = verify_model_witness(initial, model, corpus, witness)
    paths = [item["path"] for item in [result["dead_end_witness"]] if item]
    if route:
        paths.append(route["steps"])
    report["action_sources"] = {step["action_id"]: result["action_sources"][step["action_id"]]
                                for path in paths for step in path}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    try:
        require(args.bundle.is_file(), "BUNDLE_FILE_REQUIRED")
        with args.bundle.open("rb") as stream:
            raw = stream.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "BUNDLE_TOO_LARGE")
        report = inspect(json.loads(raw.decode("utf-8"), object_pairs_hook=unique))
    except Hold as exc:
        report = dict(status="HOLD", reason=str(exc))
    except (ValueError, KeyError, TypeError, OSError, RecursionError, OverflowError):
        report = dict(status="HOLD", reason="INVALID_OR_UNREADABLE_BUNDLE")
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0 if report["status"] == "STATIC_CANDIDATE" else 2


if __name__ == "__main__":
    raise SystemExit(main())

"""Read four OpenAzrael snapshot files and print a local Studio report."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import re
import sys

DEV = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(DEV / "glca"), str(DEV / "native_worker/godot_candidate")]
from glca.core import require
from glca.inspect_model import unique
from glca.retail import solve_model
from godot_build import validate_preset

GRAPH = "data/retail_k001_runtime_transition_evidence_v1.json"


def config(raw):
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.read_string(raw.decode("utf-8-sig"))
    return parser


def inspect(root, preset, start, goal):
    hashes = {}

    def read(name):
        path = root / name
        require(path.resolve().is_relative_to(root.resolve()) and path.is_file(), "SOURCE_FILE")
        with path.open("rb") as stream:
            raw = stream.read(8 * 1024 * 1024 + 1)
        require(len(raw) <= 8 * 1024 * 1024, "SOURCE_SIZE")
        hashes[name] = hashlib.sha256(raw).hexdigest()
        return raw

    app = config(read("project.godot"))["application"]
    title = json.loads(app["config/name"])
    require(isinstance(title, str) and title.startswith("OpenAzrael") and len(title) <= 120, "PROJECT")
    require(json.loads(app["run/main_scene"]) == "res://main.tscn" and
            read("main.tscn").lstrip().startswith(b"[gd_scene"), "MAIN_SCENE")
    raw = read("export_presets.cfg")
    require(re.fullmatch(r"[A-Za-z0-9 ._-]{1,100}", preset), "PRESET_NAME")
    validate_preset(dict(schema="OpenRemaster.GodotDevBuildPlan.v2", preset=preset,
                         resource_metadata=True, console_wrapper=True, sidecar_pck=True), raw)
    graph = json.loads(read(GRAPH), object_pairs_hook=unique)
    require(graph["schema"] == "openazrael.retail_k001.runtime_transition_evidence"
            and graph["version"] == 1 and graph["evidence_state"] == "STRUCTURAL_HIGH", "GRAPH")
    rooms = sorted(graph["rooms"])
    require(all(re.fullmatch(r"R[0-9]{1,6}", room) for room in rooms), "ROOM_ID")
    require(start != goal and start in rooms and goal in rooms, "ENDPOINTS")
    edges, triggers = [], {}
    for room in rooms:
        for item in graph["rooms"][room]["triggers"]:
            dest, name = item["destination"], item["name"]
            require(item["role"] == "outgoing_transition_trigger" and dest in rooms and
                    re.fullmatch(r"[A-Za-z0-9_-]{1,80}", name), "TRIGGER")
            # This graph describes declared connections only. No gameplay guards are inferred.
            edges.append({"from": room, "to": dest, "guard": True})
            triggers.setdefault((room, dest), []).append(name)
    analysis = solve_model(rooms, edges, start, [goal], limit=256)
    route = [dict(step, trigger=min(triggers[step["before"], step["after"]]))
             for step in analysis["path_witnesses"].get(goal, [])]
    return dict(schema="OpenRemaster.StudioProjectReview.v1", project=title, files=hashes,
                glca=dict(start=start, goal=goal, rooms=len(rooms), edges=len(edges), route=route),
                godot=dict(preset=preset, scope="PRESET_ONLY"), runtime_verified=False,
                may_dispatch=False, production_go=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--preset", default="Windows Candidate 6")
    parser.add_argument("--start", default="R34")
    parser.add_argument("--goal", default="R35")
    args = parser.parse_args()
    try:
        result = inspect(args.snapshot, args.preset, args.start, args.goal)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, RecursionError, configparser.Error) as error:
        print(json.dumps(dict(status="HOLD", reason=str(error) if re.fullmatch(
            r"[A-Z_]{1,80}", str(error)) else "INVALID_PROJECT_INPUT")))
        sys.exit(2)
    print(json.dumps(result, indent=2))

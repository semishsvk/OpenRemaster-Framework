import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "tools/inspect_openazrael.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "project.godot").write_text('[application]\nconfig/name="OpenAzrael Test"\nrun/main_scene="res://main.tscn"')
        (self.root / "main.tscn").write_text("[gd_scene format=3]")
        self.preset = self.root / "export_presets.cfg"
        self.preset.write_text("""[preset.0]
name="Windows Candidate 6"
platform="Windows Desktop"
[preset.0.options]
codesign/enable=false
application/modify_resources=true
debug/export_console_wrapper=1
binary_format/embed_pck=false
""")
        (self.root / "data").mkdir()
        self.graph = self.root / "data/retail_k001_runtime_transition_evidence_v1.json"
        rooms = {"R34":{"triggers":[dict(name="door", destination="R35", role="outgoing_transition_trigger")]},
                 "R35":{"triggers":[]}}
        self.graph.write_text(json.dumps(dict(schema="openazrael.retail_k001.runtime_transition_evidence",
                                              version=1,evidence_state="STRUCTURAL_HIGH",rooms=rooms)))

    def check(self, code, *args):
        process = subprocess.run([sys.executable, "-I", "-B", str(TOOL), str(self.root), *args],
                                 capture_output=True, timeout=15)
        self.assertEqual(process.returncode, code, process.stderr)
        return json.loads(process.stdout)

    def test_one_way_and_reverse(self):
        report = self.check(0)
        self.assertEqual(report["glca"]["route"][0]["trigger"], "door")
        self.assertEqual(len(report["files"]), 4)
        self.assertFalse(report["runtime_verified"] or report["may_dispatch"] or report["production_go"])
        self.assertEqual(self.check(0, "--start","R35","--goal","R34")["glca"]["route"], [])

    def test_signing_is_blocked(self):
        self.preset.write_text(self.preset.read_text().replace("enable=false","enable=true"))
        self.assertEqual(self.check(2)["reason"],"SIGNING_FORBIDDEN")

    def test_invalid_destination(self):
        self.graph.write_text(self.graph.read_text().replace('"destination": "R35"', '"destination": "R99"'))
        self.assertEqual(self.check(2)["status"],"HOLD")

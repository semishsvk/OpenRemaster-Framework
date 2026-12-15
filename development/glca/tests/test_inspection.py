import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "example-key.json"


class InspectionTests(unittest.TestCase):
    def run_cli(self, raw, expected):
        with tempfile.TemporaryDirectory() as work:
            bundle = Path(work) / "model.json"
            bundle.write_bytes(raw)
            result = subprocess.run([sys.executable, "-B", "-m", "glca.inspect_model", str(bundle)],
                                    cwd=ROOT, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(bundle.read_bytes(), raw)
            return json.loads(result.stdout)

    def test_example_replays_alternative(self):
        report = self.run_cli(EXAMPLE.read_bytes(), 0)
        self.assertEqual(report["dead_end_witness"]["path"][0]["action_id"], "discard-key")
        self.assertEqual(report["alternative_route"]["steps"][0]["action_id"], "unlock-door")
        self.assertEqual(report["route_check"]["steps_checked"], 1)
        self.assertEqual(set(report["action_sources"]), {"discard-key", "unlock-door"})
        self.assertFalse(report["original_game_validated"])

    def test_incomplete_model_holds(self):
        bundle = json.loads(EXAMPLE.read_bytes())
        bundle["model"]["endings"] = []
        report = self.run_cli(json.dumps(bundle).encode(), 2)
        self.assertEqual(report["status"], "HOLD")
        self.assertTrue(report["unknown_count"])
        self.assertIsNone(report["alternative_route"])

    def test_ambiguous_or_malformed_input(self):
        for raw in (b'{"model":1,"model":2}', b'{', b'[]'):
            with self.subTest(raw=raw):
                self.assertEqual(self.run_cli(raw, 2)["status"], "HOLD")

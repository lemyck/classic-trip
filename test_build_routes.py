import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import io
import build_routes

class RouteGuardTests(unittest.TestCase):
    def run_candidate(self, modifier="straight", classes=()):
        legs = [{"distance": 1000, "steps": [
            {"distance": 1000, "name": "Test", "maneuver": {"type": "turn", "modifier": modifier},
             "intersections": [{"classes": list(classes)}]},
            {"distance": 0, "maneuver": {"type": "arrive"}}
        ]} for _ in build_routes.points]
        data = {"code": "Ok", "routes": [{"legs": legs, "distance": sum(leg["distance"] for leg in legs),
                "geometry": {"type": "LineString", "coordinates": [[6.129,45.899],[6.129,45.899]]}}]}
        return patch("urllib.request.urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(data).encode()))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        old = os.getcwd()
        os.chdir(self.temp.name)
        self.addCleanup(os.chdir, old)
        argv = patch.object(sys, "argv", ["build_routes.py", "https://example.invalid"])
        argv.start()
        self.addCleanup(argv.stop)

    def test_uturn_rejected(self):
        with self.run_candidate(modifier="uturn"), self.assertRaises(RuntimeError):
            build_routes.main()
        self.assertFalse(Path("CT74-001.draft.json").exists())
        self.assertFalse(json.loads(Path("CT74-001.diagnostic.json").read_text())["validated"])

    def test_motorway_rejected(self):
        with self.run_candidate(classes=("motorway",)), self.assertRaises(RuntimeError):
            build_routes.main()
        self.assertFalse(Path("CT74-001.draft.json").exists())

    def test_clean_candidate_still_requires_manual_validation(self):
        with self.run_candidate():
            build_routes.main()
        result = json.loads(Path("CT74-001.draft.json").read_text())
        self.assertFalse(result["validated"])
        self.assertEqual(len(result["legs"]), 6)
        self.assertEqual(result["distance"], 7)
        merged = next(l for l in result["legs"] if l["from"] == "Doussard")
        self.assertEqual(merged["to"], "Col de Leschaux")
        self.assertEqual(merged["distance"], 2)
        self.assertEqual(sum(s["distance"] for s in merged["steps"]), 2)
        self.assertIn("Passage : La Chapelle-Saint-Maurice", [s["instruction"] for s in merged["steps"]])
        self.assertEqual(result["legs"][-1]["to"], result["legs"][0]["from"])

if __name__ == "__main__":
    unittest.main()

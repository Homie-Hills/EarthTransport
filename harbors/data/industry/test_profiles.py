"""Check source reproducibility and synthetic limits without opening a game."""
import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("industry_compiler", HERE / "compile.py")
compiler = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compiler)


def rows(file):
    return {p["id"]: p for p in json.loads((HERE / file).read_text(encoding="utf-8"))["ports"]}


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.site = {"id": "example", "candidates": [dict(lon=24, lat=57, ref="n1")]}

    def test_evidence_reproduces_all_profiles(self):
        catalog = rows("../ports.json")
        targets = rows("industry.json")
        records = rows("evidence.json")
        self.assertEqual(set(targets), {k for k, v in catalog.items() if v["kind"] == "commercial"})
        self.assertEqual(set(targets), set(records))
        for pid, report in records.items():
            with self.subTest(port=pid):
                features = report["features"]
                self.assertEqual(len(features), len({f["ref"] for f in features}))
                projected, source = compiler.profile(catalog[pid], features)
                self.assertEqual(projected, targets[pid])
                self.assertEqual(source, report)
                self.assertEqual([c["ref"] for c in projected["candidates"]],
                                 [c["ref"] for c in catalog[pid]["candidates"]])
                self.assertTrue(all(c["score"] >= 0 and abs(c["dx"]) <= 1 and abs(c["dz"]) <= 1
                                    for c in projected["candidates"]))

    def test_sparse_fallback(self):
        p, _ = compiler.profile(self.site, [])
        self.assertEqual((p["berths"], p["warehouses"], p["cranes"], p["stacks"]), (2, 1, 1, 2))
        self.assertEqual((p["dx"], p["dz"], p["cargo"]), (0, 0, "mixed"))
        self.assertEqual(p["candidates"][0]["score"], 0)

    def test_commercial_evidence_and_direction(self):
        self.site["candidates"].append(dict(lon=24.03, lat=57, ref="n2"))
        ferry = dict(lon=24, lat=57, ref="n3", kind="ferry")
        crane = dict(lon=24.03, lat=57.001, ref="n4", kind="crane", model="portal_crane")
        distant_shed = dict(lon=23.99, lat=57, ref="n5", kind="warehouse")
        p, _ = compiler.profile(self.site, [ferry, crane, distant_shed])
        first, second = p["candidates"]
        self.assertEqual(first["score"], 0)
        self.assertGreater(second["score"], first["score"])
        self.assertEqual(second["dz"], -1)
        self.assertEqual(p["mappedWarehouses"], 0)

    def test_dense_limits_and_ambiguous_cargo(self):
        features = [dict(lon=24, lat=57.001, ref=f"{kind}{i}", kind=kind,
                         category="tanker" if i % 2 else "timber")
                    for kind in ("berth", "warehouse", "crane") for i in range(32)]
        p, _ = compiler.profile(self.site, features)
        self.assertEqual((p["berths"], p["warehouses"], p["cranes"], p["stacks"]), (3, 2, 2, 5))
        self.assertEqual(p["cargo"], "mixed")
        features[0]["category"] = "tanker"
        self.assertEqual(compiler.profile(self.site, features)[0]["cargo"], "liquid")


if __name__ == "__main__":
    unittest.main()

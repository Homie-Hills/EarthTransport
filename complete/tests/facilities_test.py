"""Offline tests for depot screening. Run with the BuildLV Python environment."""

import csv
import io
import json
import runpy
import sys
import unittest
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def screening(folder):
    with (folder / "screening.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def point(metres):
    return [24, 56 + metres / 111320]


class FacilitySelection(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name)
        # The script reads its cache path at import. Keep its production entry point inactive.
        script = root / "facilities.py"
        with patch.object(sys, "argv", [str(script), tmp.name]):
            self.choose = runpy.run_path(str(script))["choose"]

    def select(
        self, *, places=(), branches=0, siding=0, kind="station", ports="E", micro=False, second=False
    ):
        def site(name, category, distance):
            return {
                "name": name,
                "uid": "XX/" + name,
                "country": "XX",
                "kind": category,
                "coord": point(distance),
            }

        stations = [dict(site("A", kind, 0), micro=micro)]
        links = []
        for i, port in enumerate(ports, 1):
            stations.append(site(f"Loop{i}", "loop", 500 * i))
            a, b = (0, i) if port in "ES" else (i, 0)
            links.append({"a": a, "b": b, "ns": int(port in "NS")})
        if second:
            stations.append(site("B", "station", 1200))
            links.append({"a": 1, "b": len(stations) - 1, "ns": 0})

        # Extra branches and siding outside 850 m, and a main line within it, must not count.
        evidence = {
            "date": "2026-12-26",
            "sha256": "a" * 64,
            "places": [{"ref": ref, "kind": k, "coord": point(d)} for ref, k, d in places],
            "switches": [point(849 - i) for i in range(branches)] + [point(851)],
            "tracks": [[*point(849), siding, True], [*point(851), 20000, True], [*point(10), 20000, False]],
        }
        (self.cache / "XX-depots.json").write_text(json.dumps(evidence), encoding="utf8")
        doc = {"stations": stations, "links": links, "countries": ["XX"]}
        out = self.cache / "results"
        with redirect_stdout(io.StringIO()):
            selected = self.choose(doc, out)
        self.assertEqual(selected, read(out / "facilities.json"))
        rows = screening(out)
        self.assertEqual([r["name"] for r in rows], ["A", "B"] if second else ["A"])
        self.assertEqual((int(rows[0]["branchNodes"]), int(rows[0]["sidingMetres"])), (branches, siding))
        return selected, rows

    def test_nearest_mapped_turntable_beats_inference_and_merges_duplicate_node(self):
        places = [("n1", "turntable", 95), ("w2", "triangle", 300), ("w3", "turntable", 100)]
        selected, rows = self.select(places=places, branches=40, siding=15000)
        self.assertEqual(set(rows[0]["source"].split()), {"w2", "w3"})
        (candidate,) = selected
        self.assertEqual((candidate["basis"], candidate["table"]), ("mapped", True))
        self.assertEqual((candidate["reference"]["ref"], candidate["reference"]["metres"]), ("w3", 100))

    def test_map_feature_assigned_only_to_nearest_named_site(self):
        selected, rows = self.select(places=[("n8", "triangle", 725)], second=True)
        self.assertEqual([r["source"] for r in rows], ["", "n8"])
        (candidate,) = selected
        self.assertEqual((candidate["name"], candidate["basis"], candidate["table"]), ("B", "mapped", False))
        self.assertEqual(candidate["reference"]["metres"], 475)

    def test_mapping_range_and_missing_evidence(self):
        for places in ([], [("w4", "depot", 50)], [("n6", "turntable", 1101)]):
            with self.subTest(places=places):
                selected, rows = self.select(places=places)
                self.assertFalse(selected)
                self.assertEqual(rows[0]["decision"], "no qualifying evidence")
        selected, _ = self.select(places=[("n6", "turntable", 1099)])
        self.assertEqual(selected[0]["basis"], "mapped")

    def test_inference_requires_both_thresholds_and_a_terminal_station_or_yard(self):
        for kind, ports, branches, siding, expected in [
            ("station", "E", 40, 15000, True),
            ("yard", "N", 40, 15000, True),
            ("yard", "E", 39, 15000, False),
            ("station", "E", 40, 14999, False),
            ("halt", "E", 80, 30000, False),
            ("stop", "E", 80, 30000, False),
            ("station", "ES", 80, 30000, False),
        ]:
            with self.subTest(kind=kind, ports=ports, branches=branches, siding=siding):
                selected, rows = self.select(kind=kind, ports=ports, branches=branches, siding=siding)
                self.assertEqual(bool(selected), expected)
                self.assertEqual(rows[0]["basis"], "inferred" if expected else "none")
                if expected:
                    self.assertFalse(selected[0]["table"])
                    self.assertIsNone(selected[0]["reference"])

    def test_mapped_equipment_still_needs_a_free_standard_exit(self):
        for ports, micro, fits in [
            ("W", True, False),
            ("EW", False, False),
            ("EN", False, False),
            ("ENS", False, False),
            ("ES", False, True),
            ("NW", False, True),
        ]:
            with self.subTest(ports=ports, micro=micro):
                selected, rows = self.select(ports=ports, micro=micro, places=[("w4", "turntable", 10)])
                self.assertEqual(bool(selected), fits)
                self.assertEqual(rows[0]["basis"], "mapped")
                self.assertEqual(rows[0]["decision"], "survey" if fits else "no free standard exit")


class PublishedScreening(unittest.TestCase):
    def test_combined_catalogue(self):
        data = root.parent / "europe/data"
        doc = read(data / "network.json")
        rows = screening(data)
        sites = {s["name"]: s for s in doc["stations"] if s["kind"] not in ("loop", "border")}
        exits = {s["name"]: [] for s in doc["stations"]}
        for e in doc["links"]:
            a, b = (doc["stations"][e[key]] for key in ("a", "b"))
            exits[a["name"]].append("S" if e["ns"] else "E")
            exits[b["name"]].append("N" if e["ns"] else "W")
        self.assertCountEqual([r["name"] for r in rows], sites.keys())
        selected = read(data / "facilities.json")
        self.assertCountEqual(
            [c["name"] for c in selected], [r["name"] for r in rows if r["decision"] == "survey"]
        )
        self.assertEqual(Counter(r["basis"] for r in rows), {"mapped": 16, "inferred": 5, "none": 525})
        self.assertEqual(Counter(c["basis"] for c in selected), {"mapped": 4, "inferred": 5})
        for r in rows:
            with self.subTest(name=r["name"]):
                s = sites[r["name"]]
                self.assertEqual((r["country"], r["kind"]), (s["country"], s["kind"]))
                ports = r["ports"]
                self.assertEqual(ports, "".join(sorted(exits[s["name"]])))
                branches, siding = int(r["branchNodes"]), int(r["sidingMetres"])
                if r["basis"] == "mapped":
                    self.assertTrue(r["source"])
                    self.assertIn(r["facility"], ("turntable", "triangle"))
                else:
                    infer = (
                        len(ports) == 1
                        and s["kind"] in ("station", "yard")
                        and branches >= 40
                        and siding >= 15000
                    )
                    expected = ("inferred", "triangle") if infer else ("none", "")
                    self.assertEqual((r["basis"], r["facility"]), expected)
                fits = not s.get("micro") and (len(ports) == 1 or ports in ("ES", "NW"))
                if not r["facility"] or not fits:
                    self.assertEqual(
                        r["decision"], "no free standard exit" if r["facility"] else "no qualifying evidence"
                    )
                    continue
                self.assertEqual(r["decision"], "survey")
                c = next(c for c in selected if c["name"] == s["name"])
                self.assertEqual(
                    (c["uid"], c["basis"], c["table"]), (s["uid"], r["basis"], r["facility"] == "turntable")
                )
                self.assertEqual((c["branches"], c["sidingMetres"]), (branches, siding))
                if c["basis"] == "mapped":
                    ref = c["reference"]
                    self.assertIn(ref["ref"], r["source"].split())
                    self.assertEqual(ref["kind"], r["facility"])
                    self.assertLessEqual(ref["metres"], 1100)
                else:
                    self.assertIsNone(c["reference"])


if __name__ == "__main__":
    unittest.main()

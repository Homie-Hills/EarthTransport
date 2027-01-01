"""Offline catalogue integrity checks. Never count a survey as a completed berth."""
import json
import sys
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compile import BALTIC, UNRESOLVED, build, eligible
sys.path.insert(0, str(HERE.parents[1]))
from accuracy import read, metres


def rows():
    return [json.loads(line) for line in (HERE/"evidence.jsonl").read_text(encoding="utf8").splitlines()]


class WorldTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = rows()
        cls.by_id = {p["index_no"]:p for p in cls.data}
        cls.sites = read(HERE/"ports.json")["ports"]
        cls.facilities = read(HERE/"industry.json")["ports"]
        cls.baltic = read(HERE.parent/"ports.json")["ports"] + read(HERE.parent/"baltic/ports.json")["ports"]

    def test_inventory(self):
        source = read(HERE/"manifest.jsonl")
        self.assertTrue(all(eligible(p) for p in self.data))
        self.assertFalse(any(eligible(p) for p in source["omitted"]))
        self.assertEqual(len(self.data), len(self.by_id))
        self.assertEqual(len(self.data)+len(source["omitted"]), source["rows"])
        self.assertEqual({p["id"] for p in self.sites}, {f"wpi{n}" for n in self.by_id if n not in BALTIC and n not in UNRESOLVED})
        self.assertEqual(len({p["id"] for p in self.sites+self.baltic}),3696)
        self.assertEqual(len({p.get("country","LV") for p in self.sites+self.baltic}),191)

    def test_reuse(self):
        old = {p["id"]:p for p in self.baltic}
        for n, key in BALTIC.items():
            p = self.by_id[n]
            self.assertEqual(p["country"], old[key].get("country","LV"))
            self.assertLess(min(metres((p["longitude"],p["latitude"]),(a["lon"],a["lat"]))
                                for a in old[key]["candidates"]), 8000, key)

    def test_anchors(self):
        for p in self.sites:
            w = self.by_id[int(p["id"][3:])]
            self.assertEqual(p["country"], w["country"])
            self.assertEqual(p,build(w,list(reversed(w["coast"])))[0])
            self.assertTrue(1 <= len(p["candidates"]) <= 4)
            self.assertEqual(len({a["ref"] for a in p["candidates"]}),len(p["candidates"]))
            for a in p["candidates"]:
                xy = a["lon"],a["lat"]
                self.assertTrue(-180 <= xy[0] <= 180 and -90 < xy[1] < 90)
                distance=metres(xy,(w["longitude"],w["latitude"]))
                if "/ne" in a["ref"]:
                    self.assertEqual(len(p["candidates"]), 2)
                    self.assertEqual(p["candidates"][0]["ref"],p["id"])
                    self.assertFalse(w["coast"])
                    self.assertEqual(w["alternate"]["name"].casefold(),p["name"].casefold())
                    self.assertTrue(3800 < distance < 30100)
                else:
                    self.assertLess(distance,4000,p["name"])

    def test_facilities(self):
        self.assertEqual({f["id"] for f in self.facilities},
                         {p["id"] for p in self.sites if p["kind"]=="commercial"})
        for f in self.facilities:
            w = self.by_id[int(f["id"][3:])]
            self.assertTrue(1 <= f["berths"] <= 3)
            self.assertTrue(any(w[k]=="Y" for k in ("cargowharf","cranefixed","cranemobil","cranefloat")))
            self.assertEqual(f,build(w,w["coast"])[1])


if __name__ == "__main__":
    unittest.main()

"""Offline regression checks. Run python -B central/tests_depots.py from EarthTransport."""

import csv
import unittest

import osmium as osm

if __package__:
    from . import depots as d
else:
    import depots as d


def station(name="New", x=16.0):
    return {
        "name": name,
        "uid": "PL/" + name,
        "kind": "station",
        "coord": [x, 52.0],
        "country": "PL",
    }


def turntable(ref="w123", x=16.0):
    return {"kind": "turntable", "ref": ref, "coord": [x, 52.0]}


def extract(gauge=1435):
    """Three curved arms with outward tails at each junction and one tagged table."""
    nodes = [
        (0, -200),
        (-175, 100),
        (175, 100),
        (-5, -155),
        (-140, 74),
        (-135, 80),
        (135, 80),
        (140, 74),
        (5, -155),
        (0, -250),
        (-210, 120),
        (210, 120),
    ]
    xml = ['<osm version="0.6">']
    for i, (x, y) in enumerate(nodes, start=1):
        xml.append(f'<node id="{i}" lat="{52 + y / 111320}" lon="{16 + x / 68500}"/>')
    xml.append(
        '<node id="13" lat="52" lon="16"><tag k="railway" v="turntable"/></node>'
    )
    xml.append(
        '<node id="14" lat="52" lon="16.1"><tag k="railway" v="turntable"/><tag k="disused" v="yes"/></node>'
    )
    paths = [(1, 4, 5, 2), (2, 6, 7, 3), (3, 8, 9, 1), (1, 10), (2, 11), (3, 12)]
    for i, path in enumerate(paths, start=1):
        xml.append(f'<way id="{i}">')
        xml.extend(f'<nd ref="{n}"/>' for n in path)
        xml.append('<tag k="railway" v="rail"/><tag k="service" v="yard"/>')
        xml.append(f'<tag k="gauge" v="{gauge if i == 1 else 1435}"/></way>')
    return osm.io.FileBuffer(("".join(xml) + "</osm>").encode(), "osm")


class Screening(unittest.TestCase):
    def test_regional_overlap_and_triangle_geometry(self):
        single = d.collect([extract()])
        self.assertEqual(d.collect([extract(), extract()]), single)
        self.assertEqual(len(single["switches"]), 3)
        self.assertEqual(len(single["sidings"]), 12)
        self.assertEqual(
            [p["kind"] for p in single["places"]], ["turntable", "triangle"]
        )
        self.assertEqual(
            [p["kind"] for p in d.collect([extract(1520)])["places"]], ["turntable"]
        )

    def test_one_station_per_mapped_feature(self):
        sites = [station(), station("Other", 16.0002)]
        outline = turntable("w5", 16.0002)
        # The centre and outline straddle the nearest-stop boundary.
        places = [turntable("n4"), outline, outline, turntable("w6", 17)]
        found = d.assign(sites, places, [])
        self.assertEqual(found, [[], [dict(outline, metres=0)]])
        self.assertEqual(d.assign(sites, places, [outline]), [[], []])
        self.assertEqual(d.assign(sites, list(reversed(places)), []), found)

    def test_thresholds_and_platforms(self):
        s = station()
        self.assertEqual(d.measure([s], {"switches": [], "sidings": []}), [(0, 0)])
        data = {
            "switches": [[16, 52]] * 40 + [[16.02, 52]],
            "sidings": [[16, 52, 15000], [16.02, 52, 2000]],
        }
        self.assertEqual(d.measure([s], data), [(40, 15000)])
        row, inferred = d.decision(s, "E", [], 40, 15000)
        self.assertEqual(row["basis"], "inferred")
        self.assertFalse(inferred["table"])
        for branches, metres in ((39, 15000), (40, 14999)):
            self.assertIsNone(d.decision(s, "E", [], branches, metres)[1])
        self.assertIsNone(d.decision(dict(s, kind="halt"), "E", [], 40, 15000)[1])
        self.assertIsNone(d.decision(s, "ES", [], 40, 15000)[1])
        mapped = [dict(turntable(), metres=5)]
        for ports in ("E", "N", "NW", "ES"):
            row, candidate = d.decision(s, ports, mapped, 50, 18000)
            self.assertEqual(row["basis"], "mapped")
            self.assertTrue(candidate["table"])
        for ports in ("EW", "NS", "ENW", "SW", "EN", ""):
            self.assertIsNone(d.decision(s, ports, mapped, 50, 18000)[1])
        self.assertIsNone(d.decision(dict(s, micro=True), "W", mapped, 50, 18000)[1])

    def test_baseline_preserved(self):
        doc = d.load(d.BASE / "network.json")
        inventory, rows, _ = d.screen(doc, None)
        self.assertEqual(inventory, d.load(d.BASE / "facilities.json"))
        with (d.BASE / "screening.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(rows, list(csv.DictReader(f)))

    def test_bialystok_can_expand_laterally_only(self):
        doc = d.load(d.BASE / "network.json")
        base = d.load(d.BASE / "facilities.json")
        i = next(i for i, s in enumerate(doc["stations"]) if s["name"] == "Białystok")
        n = len(doc["stations"])
        doc["stations"].extend([station("West", 16.0), station("East", 23.1300717)])
        doc["stations"][-1]["coord"] = base[-1]["reference"]["coord"]
        doc["links"].extend([{"a": n, "b": i, "ns": 0}, {"a": i, "b": n + 1, "ns": 0}])

        def scan(tag):
            self.assertEqual(tag, "PL")
            return {
                "sources": {},
                "switches": [],
                "sidings": [],
                "places": [base[-1]["reference"], turntable()],
            }

        inventory, rows, _ = d.screen(doc, scan)
        self.assertEqual(inventory[:-1], base)
        self.assertEqual(inventory[-1]["name"], "West")
        self.assertEqual(
            next(r for r in rows if r["name"] == "Białystok")["ports"], "ENW"
        )
        self.assertEqual(rows[-1]["basis"], "none")
        doc["links"].append({"a": i, "b": n, "ns": 1})
        with self.assertRaisesRegex(ValueError, "Changed depot exits"):
            d.screen(doc, scan)

    def test_duplicate_keys_and_unrelated_depot_changes_rejected(self):
        doc = d.load(d.BASE / "network.json")
        for key in ("uid", "name", "ref"):
            doc["stations"].append(dict(station(), **{key: doc["stations"][0][key]}))
            with self.assertRaisesRegex(ValueError, "Duplicate station"):
                d.screen(doc, None)
            doc["stations"].pop()
        i = next(i for i, s in enumerate(doc["stations"]) if s["name"] == "Muuga")
        doc["links"].append({"a": i, "b": len(doc["stations"]), "ns": 0})
        doc["stations"].append(station())
        with self.assertRaisesRegex(ValueError, "Changed depot exits"):
            d.screen(doc, None)


if __name__ == "__main__":
    unittest.main()

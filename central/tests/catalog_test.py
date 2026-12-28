"""Synthetic tests with no game installation, downloaded extracts or generated files."""

import unittest
from copy import deepcopy

import shapely as sh
from catalog import Findings, graph_audit
from rail_sources import forward, lines, reverse, site_audit


def station(i, country="PL"):
    p = [19 + i * 0.02, 53]
    return {
        "uid": f"{country}/n{i}",
        "ref": f"n{i}",
        "country": country,
        "sid": i + 1,
        "name": f"City {i}",
        "kind": "station",
        "hub": "PL/n0",
        "coord": p,
        "build": p,
    }


def plan():
    sites = [station(0), station(1), station(2, "CZ")]
    links = [
        {"a": i, "b": i + 1, "ns": 0, "ways": ["w1"], "trace": [sites[i]["coord"], sites[i + 1]["coord"]]}
        for i in range(2)
    ]
    return {"stations": sites, "airports": [], "countries": ["PL", "CZ"], "links": links, "prime": []}


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.issues = Findings()
        self.doc = plan()
        self.old = deepcopy(self.doc)
        self.old["stations"].pop()
        self.old["links"].pop()
        self.track = lines([[19, 53], [19.04, 53]])
        self.ways = {"w1": ("PL", "main", "1435", self.track)}

    def test_incremental_crossing(self):
        graph, added = graph_audit(self.old, self.doc, self.issues, partial=True)
        self.assertFalse(self.issues.failed())
        self.assertEqual(len(added), 1)
        self.assertEqual(graph["reachableAddedNamed"]["CZ"], 1)
        self.assertEqual(graph["newBorders"]["CZ-PL"], [{"a": "PL/n1", "b": "CZ/n2"}])
        graph_audit(self.old, self.doc, self.issues)
        self.assertEqual(self.issues.counts["error", "missing direct Polish crossing"], 2)

    def test_simultaneous_regressions(self):
        self.doc["links"][0]["ways"] = ["w88"]
        self.doc["stations"][0]["coord"] = [19, 53.01]
        self.doc["links"].pop()
        graph_audit(self.old, self.doc, self.issues, partial=True)
        errors = {k for level, k in self.issues.counts if level == "error"}
        self.assertEqual(
            errors,
            {
                "changed baseline link",
                "changed or missing baseline stations",
                "isolated site",
                "inconsistent or unreachable hub",
            },
        )

    def test_any_nearby_way_but_missing_citation_is_flagged(self):
        self.doc["links"][1]["ways"] = ["w999"]
        report = forward(self.doc["links"], self.doc["stations"], self.ways, set(), self.issues, {"PL", "CZ"})
        self.assertEqual(report["checkedLinks"], 2)
        self.assertFalse(self.issues.failed())
        self.assertEqual(self.issues.counts["warning", "uncorroborated way references"], 1)

    def test_interior_spike_and_reverse_coverage(self):
        self.doc["links"][1]["trace"].insert(1, [19.03, 53.001])
        forward(self.doc["links"], self.doc["stations"], self.ways, set(), self.issues, {"PL", "CZ"})
        self.assertEqual(self.issues.counts["error", "trace >10 blocks from any rail"], 1)
        trace = sh.STRtree([lines(self.doc["links"][0]["trace"])])
        coverage = reverse({("PL", "main"): [self.track]}, {"PL": sh.box(18, 52, 20, 54)}, trace)
        # Half of the way is traced, followed by 20 blocks of proximity. Midpoint
        # sampling can move the cut by up to half of a ten-block interval.
        self.assertAlmostEqual(
            coverage["PL/main"]["within20BlocksPct"],
            50 + 2000 / self.track.length,
            delta=500 / self.track.length + 0.01,
        )

    def test_merged_and_omitted_stations(self):
        self.doc["stations"][0]["aliases"] = ["Old name"]
        raw = {("PL", "n3"): ("Old name", "halt", [19, 53]), ("PL", "n4"): ("Missing", "halt", [19.01, 53])}
        report, missing = site_audit(
            self.doc["stations"], 3, raw, sh.STRtree([self.track]), set(), self.issues
        )
        self.assertEqual(report["coverage"]["PL"]["nearbyNameOrAlias"], 1)
        self.assertEqual(report["coverage"]["PL"]["unmatchedWithin20BlocksOfTrace"], 1)
        self.assertEqual(missing[0][1], "n4")


if __name__ == "__main__":
    unittest.main()

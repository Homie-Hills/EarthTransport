"""Offline checks for matching only the mapped portion of a mixed bridge."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from viaducts import extract, promote


def line(a, b, y=0):
    return [extract.ll((x, y)) for x in (a, b)]


def length(record):
    return sum(s[-1] for s in extract.segments(map(extract.xy, record[2])))


class ViaductTests(unittest.TestCase):
    def test_shared_ways(self):
        tagged = {"railway": "rail", "bridge": "viaduct"}
        rows = [
            ["w1", tagged, line(20, 60)],
            ["w2", tagged, line(140, 60)],
            ["w3", {**tagged, "disused": "yes"}, line(200, 280)],
            ["w4", tagged, line(200, 280, 4)],
            ["w5", tagged, line(320, 358)],
        ]
        network = {"countries": ["XX"], "links": [{"ways": [r[0] for r in rows]} for _ in range(4)]}
        spans = [
            [0, 2, line(0, 82)],
            [1, 2, line(160, 82)],
            [2, 2, line(200, 280)],
            [3, 2, line(312, 370)],
            [3, 1, line(20, 90)],
        ]
        total = sum(map(length, spans))
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            (path / "XX.json").write_text(json.dumps({"rows": rows}), encoding="utf8")
            promote(network, spans, path)
            result = [(i, k, round(length(row))) for row in spans for i, k in [row[:2]]]
            self.assertEqual(
                result,
                [(0, 2, 20), (0, 3, 62), (1, 2, 20), (1, 3, 58), (2, 2, 80), (3, 2, 58), (3, 1, 70)],
            )
            self.assertAlmostEqual(total, sum(map(length, spans)), places=3)
            before = json.dumps(spans)
            promote(network, spans, path)
            self.assertEqual(before, json.dumps(spans))


if __name__ == "__main__":
    unittest.main()

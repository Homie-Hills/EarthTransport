"""Local track geometry tests for the bulk OSM screening pass."""

import math
import sys
import unittest
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scan import classify


def layout():
    # Equal-length legs curving inward and three straight outer tails.
    g = nx.Graph()
    coords = {}
    for i in range(3):
        angle = 2 * math.pi * i / 3
        for n, radius, direction in [
            (i, 120, angle),
            (i + 3, 36, angle + math.pi / 3),
            (i + 6, 195, angle),
        ]:
            coords[n] = (radius * math.cos(direction) / 111320, radius * math.sin(direction) / 111320)
        for a, b in [(i, i + 3), (i + 3, (i + 1) % 3), (i, i + 6)]:
            g.add_edge(a, b, service=True, way=10 + i, gauge="1435")
    return g, coords


class TurningGeometry(unittest.TestCase):
    def setUp(self):
        self.rail, self.coords = layout()

    def find(self):
        result = []
        classify(self.rail, self.coords, result)
        return result

    def test_curved_triangle(self):
        (triangle,) = self.find()
        self.assertEqual(triangle["kind"], "triangle")
        self.assertEqual(triangle["ways"], [10, 11, 12])
        self.assertEqual(triangle["nodes"], [0, 1, 2])

    def test_mixed_gauge(self):
        self.rail[1][3]["gauge"] = "1520"
        self.assertEqual(self.find(), [])

    def test_absent_tail(self):
        self.rail.remove_edge(1, 7)
        self.assertEqual(self.find(), [])

    def test_wrong_facing_tail(self):
        self.coords[6] = (0, 0)
        self.assertEqual(self.find(), [])

    def test_excessive_leg_length(self):
        self.coords[3] = (0, 0.03)
        self.assertEqual(self.find(), [])


if __name__ == "__main__":
    unittest.main()

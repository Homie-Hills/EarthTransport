"""Replay the checked-in port evidence without requiring fresh downloads."""
import json
import unittest

from compile import HERE, NAMES, ROSTER, compile_ports, validate


def read(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf8"))["ports"]


class BalticTests(unittest.TestCase):
    def test_evidence_replays(self):
        expected = {name: read(name) for name in ("ports", "industry", "evidence")}
        cc = {p["id"]: p["country"] for p in expected["ports"]}
        groups = {code: {} for code in NAMES}
        for row in expected["evidence"]:
            country = groups[cc[row["id"]]]
            for feature in row["anchors"] + row.get("features", []):
                self.assertEqual(country.setdefault(feature["ref"], feature), feature)
        replay = compile_ports(groups)
        validate(replay)
        self.assertEqual(expected, replay)
        for code in groups:
            groups[code] = dict(reversed(groups[code].items()))
        self.assertEqual(expected, compile_ports(groups))

    def test_country_membership(self):
        expected = {"EE": {"tallinn", "muuga", "paldiski", "parnu", "kuivastu", "virtsu"},
                    "LT": {"klaipeda", "sventoji", "nida"}}
        ports = read("ports")
        for code, names in expected.items():
            self.assertEqual(names, {p["id"] for p in ports if p["country"] == code})
        latvia = json.loads((HERE.parent / "ports.json").read_text(encoding="utf8"))["ports"]
        self.assertEqual(len(ports) + len(latvia), len({p["id"] for p in ports + latvia}))

    def test_profiles_match(self):
        ports = {p["id"]: p for p in read("ports") if p["kind"] == "commercial"}
        profiles = read("industry")
        self.assertEqual(set(ports), {p["id"] for p in profiles})
        for profile in profiles:
            port = ports[profile["id"]]
            self.assertEqual([p["ref"] for p in profile["candidates"]],
                             [p["ref"] for p in port["candidates"]])
            self.assertTrue(2 <= profile["berths"] <= 3)
            self.assertTrue(1 <= profile["warehouses"] <= 2)
            self.assertTrue(1 <= profile["cranes"] <= 2)
            self.assertTrue(2 <= profile["stacks"] <= 5)

    def test_anchor_evidence(self):
        records = {p["id"]: p for p in read("evidence")}
        for _, key, _, _, first, second, _ in ROSTER:
            anchors = records[key]["anchors"]
            self.assertEqual([first, second], [a["ref"] for a in anchors[:2]])
            self.assertIn(anchors[0]["kind"], {"berth", "pier", "ferry", "quay"})
            for anchor in anchors:
                self.assertRegex(anchor["ref"], "^[nw][0-9]+$")
                if anchor["ref"].startswith("w"):
                    self.assertIn("ends", anchor)


if __name__ == "__main__":
    unittest.main()

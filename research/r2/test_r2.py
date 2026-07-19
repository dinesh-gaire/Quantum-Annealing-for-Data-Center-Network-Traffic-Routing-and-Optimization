"""Regression checks for data parsing, path enumeration and the R1 diagnostic."""
import hashlib
import json
from collections import Counter
from itertools import combinations
import unittest

from audit import choices, instance, interactions
from sources import HERE, LOCAL, prepare, verify
from topology import fat_routes, fat_tree, inventory
from workloads import coflows, facebook, pcap, transport


def cost(routes, flips):
    loads = Counter()
    for i, (weight, old, new) in enumerate(routes):
        path = new if i in flips else old
        for edge in zip(path, path[1:]):
            loads[edge] += weight
    return sum(x*x for x in loads.values())


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prepare()
        cls.report, cls.windows = facebook()

    def test_integrity(self):
        with self.assertRaises(ValueError):
            verify(b"bad", dict(download_bytes=3, sha256="0"*64, url="fixture"))
        self.assertEqual(coflows()["jobs"], 526)
        self.assertEqual(self.report["records"], 854918)
        self.assertEqual(len(self.windows), 30)
        self.assertEqual(sum(x.total() for x in self.windows),
                         self.report["total_weight"] - self.report["intra_weight"])

    def test_capture(self):
        for name, n in [("univ1", 100743), ("univ2", 148793)]:
            info, periods = pcap(name)
            self.assertEqual(info["complete_records"], n)
            self.assertEqual(sum(info["categories"].values()), n)
            self.assertTrue(all(periods))
        self.assertEqual(transport(b"\0"*12 + b"\x08\x00")[0], "invalid_ipv4")
        self.assertEqual(transport(b"\0"*12 + b"\x86\xdd")[0], "non_ipv4")

    def test_networks(self):
        self.assertEqual(inventory("unv1.cdp.txt")["unordered_edge_pair_shortest_path_counts"],
                         {2:120, 3:32, 5:1})
        links = set(fat_tree(18))
        self.assertEqual(len(links), 2916)
        for d, n in [(1,9), (154,81)]:
            paths = set(fat_routes(0,d,18))
            self.assertEqual(len(paths), n)
            for path in paths:
                for u,v in zip(path,path[1:]):
                    self.assertTrue((u,v) in links or (v,u) in links)

    def test_reconstructed_instance(self):
        obj = instance(self.windows[0])
        edges = set(obj["physical_links_full_duplex"])
        self.assertEqual(len(edges), 620)
        self.assertEqual(len(obj["demands"]), len(self.windows[0]))
        for row in obj["demands"]:
            self.assertNotEqual(row["incumbent"], row["alternative"])
            for key in ("incumbent", "alternative"):
                s, via, d = row[key]
                self.assertEqual((s,d), (row["source"],row["destination"]))
                self.assertTrue((s,via) in edges and (d,via) in edges)
        encoded = (json.dumps(obj, indent=2, sort_keys=True)+"\n").encode()
        if (HERE/"quality.json").exists():
            expected = json.loads((HERE/"quality.json").read_text())["example"]["sha256"]
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), expected)
        if (LOCAL/"instance.json").exists():
            self.assertEqual(encoded, (LOCAL/"instance.json").read_bytes())


class InteractionTests(unittest.TestCase):
    def test_complementary_moves(self):
        a, b = ("x","a","y"), ("x","b","y")
        routes = [(4,a,b), (3,b,a), (7,a,a), (6,b,b)]
        self.assertEqual(interactions(routes)["joint_only"], 1)

    def test_direct_recalculation(self):
        groups = [(i, i%4, 5+i%5, 1+i%7) for i in range(35)]
        for fabric in ("leaf", "fat"):
            routes = list(choices(groups, fabric, 2))
            result = interactions(routes)
            baseline = cost(routes, set())
            h = [cost(routes,{i})-baseline for i in range(len(routes))]
            signed, joint_gains = [], []
            for i,j in combinations(range(len(routes)),2):
                delta = cost(routes, {i,j}) - baseline
                signed.append(delta-h[i]-h[j])
                if h[i] >= 0 and h[j] >= 0 and delta < 0:
                    joint_gains.append(-delta)
            self.assertEqual(result["nonzero"], sum(v != 0 for v in signed))
            self.assertEqual(result["negative"], sum(v < 0 for v in signed))
            self.assertEqual(result["joint_only"], len(joint_gains))
            self.assertEqual(result["best_joint_only_gain"], max(joint_gains, default=0))
            self.assertEqual(result["best_single_gain"], max(0, -min(h)))


if __name__ == "__main__":
    unittest.main()

import unittest
from audit_ct74 import audit


def way(nodes, highway):
    return {"nodes": nodes, "tags": {"highway": highway}}


class EdgeAuditTests(unittest.TestCase):
    def test_complete_route(self):
        result = audit([[1, 2, 3], [3, 4, 1]], [
            way([1, 2, 3], "secondary"),
            way([1, 4, 3], "tertiary"),
        ])
        self.assertTrue(result["osm_edge_check_passed"])
        self.assertEqual(result["edge_count"], 4)

    def test_forbidden_categories(self):
        for category in ("motorway", "motorway_link"):
            with self.subTest(category=category):
                result = audit([[1, 2]], [way([1, 2], category)])
                self.assertFalse(result["osm_edge_check_passed"])
                self.assertTrue(result["forbidden"])

    def test_nonconsecutive_nodes_do_not_match(self):
        result = audit([[1, 3]], [way([1, 2, 3], "secondary")])
        self.assertFalse(result["osm_edge_check_passed"])
        self.assertTrue(result["missing"])

    def test_conflicting_categories(self):
        result = audit([[1, 2]], [
            way([1, 2], "secondary"), way([2, 1], "tertiary")
        ])
        self.assertFalse(result["osm_edge_check_passed"])
        self.assertTrue(result["ambiguous"])

    def test_missing_annotations(self):
        for legs in ([], [[]], [[1]], [[1, 2], []], [[1, 1]]):
            with self.subTest(legs=legs):
                self.assertFalse(audit(legs, [way([1, 2], "secondary")])[
                    "osm_edge_check_passed"])

    def test_unknown_category(self):
        self.assertFalse(audit([[1, 2]], [{"nodes": [1, 2]}])[
            "osm_edge_check_passed"])


if __name__ == "__main__":
    unittest.main()

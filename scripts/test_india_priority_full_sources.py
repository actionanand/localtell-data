#!/usr/bin/env python3
import unittest
from review_india_priority_full_sources import query_for_sources, exact_geometry_multiset, TARGETS


class PrioritySourceTest(unittest.TestCase):
    def test_exact_geometry_multiset(self):
        self.assertTrue(exact_geometry_multiset({1:"a",2:"b"},{8:"b",9:"a"}))
        self.assertFalse(exact_geometry_multiset({1:"a",2:"a"},{8:"a",9:"b"}))
        self.assertFalse(exact_geometry_multiset({},{}))

    def test_complete_query(self):
        q=query_for_sources(TARGETS["JK"])
        self.assertIn("rel(id:10389354)->.r;.r out body;way(r.r);out body geom;",q)
        self.assertIn("way(id:1413214338);out body geom;",q)
        self.assertNotIn("way(id:",query_for_sources(TARGETS["RJ"]))
        self.assertNotIn("rel(id:",query_for_sources({1:("way",123)}))

    def test_pinned_source_scope(self):
        self.assertEqual(sum(len(v) for v in TARGETS.values()),5)
        self.assertEqual(TARGETS["MH"],{34191:("relation",3773898)})


if __name__=="__main__":unittest.main()

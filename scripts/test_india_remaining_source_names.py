#!/usr/bin/env python3
import json
import unittest
from review_india_remaining_source_names import history_evidence, variants


class ReviewTests(unittest.TestCase):
    def test_history_distinguishes_moved_node(self):
        src={"type":"node","id":1,"tags":{"name":"Village ABC123"}}
        row={"latitude":12.5,"longitude":78.5}
        raw=json.dumps({"elements":[
            {"type":"node","id":1,"version":1,"lat":12.0,"lon":78.5,"tags":{"name":"Other"}},
            {"type":"node","id":1,"version":2,"lat":12.5,"lon":78.5,"tags":{"name":"Village"}},
            {"type":"node","id":1,"version":3,"lat":12.5,"lon":78.5,"tags":{"name":"Village ABC123"}},
        ]}).encode()
        evidence=history_evidence(raw,src,row)
        self.assertTrue(evidence["sourceNameSeenInHistory"])
        self.assertEqual(evidence["samePointHistoricalNames"],["Village","Village ABC123"])
        self.assertFalse(evidence["versions"][0]["sameStoredPoint"])

    def test_wrong_source_rejected(self):
        with self.assertRaises(ValueError):
            history_evidence(b'{"elements":[{"type":"node","id":2}]}',
                             {"type":"node","id":1},{"latitude":0,"longitude":0})

    def test_near_variant_only_candidate(self):
        roster=[{"village_name":"Ghorakhera Ka Pura","village_code":"1"},
                {"village_name":"Other","village_code":"2"}]
        x=variants({"name":"Ghora Khera Ka Pura"},roster)
        self.assertTrue(x[0]["exactNormalizedName"])
        self.assertNotIn("changes",x[0])


if __name__=="__main__":unittest.main()

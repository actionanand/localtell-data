import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/countries"))
from country_progress import ByteProgress
from discover_country_boundaries import compact_report
from country_tools import load_country

class CountryProgressTests(unittest.TestCase):
    def test_measured_percent_and_unknown_total(self):
        out=io.StringIO()
        with redirect_stdout(out):
            meter=ByteProgress("Download",100)
            for n in range(1,101): meter.update(n)
            meter.finish(100)
            unknown=ByteProgress("Unknown",None)
            unknown.finish(13)
        text=out.getvalue()
        self.assertIn("10%",text)
        self.assertIn("100%",text)
        self.assertIn("completed 13 bytes",text)
        with self.assertRaises(ValueError): ByteProgress("Short",100).finish(90)
    def test_compact_report_excludes_unnamed_segments_keeps_failed_named_district(self):
        cfg=load_country(ROOT/"config/countries/nepal.json",allow_draft=True)
        rows=[
            {"osmType":"relation","osmId":1,"adminLevel":"4","configuredCode":"NP-P1","name":"Province"},
            {"osmType":"way","osmId":2,"adminLevel":"4","configuredCode":None,"name":None,"outerRingCount":0},
            {"osmType":"relation","osmId":3,"adminLevel":"6","name":"District","geometryIssue":"missing or open outer rings"},
            {"osmType":"way","osmId":4,"adminLevel":"6","name":None,"outerRingCount":0}
        ]
        result=compact_report({"countryCode":"NP","sourceSha256":"a"*64,"boundaries":rows},cfg)
        self.assertEqual([1],[r["osmId"] for r in result["countryCodePackCandidates"]])
        self.assertEqual([3],[r["osmId"] for r in result["districtCandidates"]])
        self.assertEqual([],result["otherPackCandidates"])
if __name__=="__main__": unittest.main()

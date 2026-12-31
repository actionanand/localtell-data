import sys
import unittest
from pathlib import Path
try:
    from osgeo import ogr
    import shapely
except ImportError:
    raise unittest.SkipTest("GDAL and Shapely required")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/marine"))
from split_marine_pack import valid_label, name_rows

class SplitMarineTests(unittest.TestCase):
    def test_no_wrong_script_or_unreviewed_fallback(self):
        self.assertTrue(valid_label("வங்காள விரிகுடா","ta"))
        self.assertTrue(valid_label("अण्डमान्-सागरः","sa"))
        for v in ["Hindi सागरः"," கடல்","கடல்\n","sea",""]:
            self.assertFalse(valid_label(v,"ta"))
        self.assertFalse(valid_label("Sea समुद्रः","sa"))
    def test_evidence_scoped_by_stable_id(self):
        def row(i,qid,label):
            return {"id":str(i),"eligible":True,"wikidata":qid,"previewLabels":None,
                    "name":f"Area {i}","sourceLabelCandidates":{"ta":label}}
        names,proof=name_rows([row(1,"Q1","கடல்"),row(2,"Q1","கடல்"),row(3,"Q2","கடல்")],
                              {"NE-1":"A","NE-2":"B","NE-3":"C"})
        self.assertEqual(names,{"ta":{"NE-3":"கடல்"},"sa":{}})
        self.assertEqual(len(proof),3)

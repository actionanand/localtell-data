import sys
import tempfile
import unittest
from pathlib import Path
try:
    import numpy as np
    import shapely
    from osgeo import ogr
except ImportError:
    raise unittest.SkipTest("marine builder dependencies: GDAL, numpy, shapely")

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/marine"))
from build_water_mask import fill_geometry, WIDTH, HEIGHT
from build_marine_pack import encode_polygons, check_labels, ERROR_METRES, ALLOWED, WITHHELD
from verify_marine_pack import decode, lookup, compare_cells

class MarinePackTests(unittest.TestCase):
    def test_partial_cells_and_small_island_are_not_water(self):
        mask=np.zeros((HEIGHT,WIDTH),dtype=bool)
        water=shapely.box(0,0,0.25,0.25).difference(shapely.box(0.121,0.121,0.122,0.122))
        self.assertTrue(fill_geometry(mask,water))
        self.assertEqual(int(mask.sum()),24)
        self.assertFalse(mask[1702,3602])
        self.assertTrue(mask[1700,3600])
        self.assertFalse(mask[1699,3600])

    def test_invalid_polygon_not_repaired_to_positive_water(self):
        mask=np.zeros((HEIGHT,WIDTH),dtype=bool)
        invalid=shapely.Polygon([(0,0),(1,1),(0,1),(1,0),(0,0)])
        self.assertFalse(fill_geometry(mask,invalid))
        self.assertFalse(mask.any())

    def test_labels_are_all_three_scripts_or_generic(self):
        check_labels(["Bay of Bengal","வங்காள விரிகுடா","वङ्गालस्य उपसागरः"])
        for bad in [["Sea","Sea","सागरः"],["Sea","கடல்","Hindi सागरः"],["Sea","கடல்"],["Sea","கடல்","सागरः\t"]]:
            with self.assertRaises(ValueError):check_labels(bad)

    def test_inland_named_sea_is_explicitly_withheld(self):
        self.assertIn("Caspian Sea",WITHHELD)
        self.assertIn("Saint Lawrence River",WITHHELD)
        self.assertNotIn("river",ALLOWED)
        self.assertNotIn("lagoon",ALLOWED)

    def test_serialized_grid_and_holes(self):
        cells=np.zeros((HEIGHT,WIDTH),dtype=np.uint16)
        cells[1700:1705,3600:3605]=3
        cells[1702,3602]=0
        info={1:("SEA",None),2:("OCEAN",None),3:("SEA",["Test Sea","சோதனைக் கடல்","परीक्षासागरः"])}
        with tempfile.TemporaryDirectory() as out:
            file=Path(out)/"test.ltwz"
            report=encode_polygons(cells,info,file)
            features,grid,vertices=decode(file)
            self.assertEqual(report["vertices"],vertices)
            self.assertEqual(compare_cells(features,cells,info),24)
            self.assertIsNone(lookup(features,grid,0.125,0.125))
            self.assertIsNone(lookup(features,grid,0.001,0.12))
            self.assertIsNone(lookup(features,grid,0.075,0.075,300))
            self.assertEqual(lookup(features,grid,0.075,0.075)[1][0],"Test Sea")

if __name__=="__main__":unittest.main()

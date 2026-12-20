import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from igdb_import import enrich

class TestIGDB(unittest.TestCase):
    def test_platform_and_region(self):
        r={"total_rating":87.2,"total_rating_count":20,"multiplayer_modes":[{"platform":8,"offlinemax":2},{"platform":6,"offlinemax":12}],"release_dates":[{"platform":8,"region":1,"date":1094515200},{"platform":6,"region":1,"date":100}],"involved_companies":[{"developer":True,"company":{"name":"Developer"}},{"developer":False,"company":{"name":"Publisher"}}]}
        e=enrich(r,1,"test")
        self.assertEqual(e["players"]["local_max"],2)
        self.assertIsNone(e["players"]["online_max"])
        self.assertEqual(e["developers"],["Developer"])
        self.assertEqual(e["release_date"],"2004-09-07")
        self.assertIsNone(enrich(r,2,"test")["release_date"])

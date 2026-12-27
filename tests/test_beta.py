import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from build_beta import make_beta,provider_url
import validate_rights as vr
import madb_editions,corroborated_editions,rcgs_editions,worldwide_conflicts
import test_rights

class BetaTests(unittest.TestCase):
    def setUp(self):
        # These tests cover preview permissions; each reviewed selection has its own tests.
        for module in (madb_editions,corroborated_editions,rcgs_editions,worldwide_conflicts):
            step=patch.object(module,"apply_evidence");step.start();self.addCleanup(step.stop)
    def test_provider_removal_and_pending_fields(self):
        fixture=test_rights.RightsTests();fixture.setUp();g=fixture.g
        cfg=vr.load(vr.ROOT/"config/beta-sources.json")
        k=g["serial"];g["media"]["cover_2d"]=f"https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/default/{k}.jpg"
        g["sources"].append({"url":cfg["xlenore"]["url"],"provider":"xlenore","rights":"pending","fields":["media.cover_2d"]})
        g["media"]["screenshots"]=["https://raw.githubusercontent.com/Luden02/psx-ps2-opl-art-database/main/PS2/SLUS_210.50/SLUS_210.50_SCR_00.png"]
        g["sources"].append({"url":cfg["luden"]["url"],"provider":"Luden","rights":"pending","fields":["media"]})
        original={k:g};baseline=copy.deepcopy(original)
        games,refs=make_beta(original,fixture.p,cfg)
        self.assertEqual(games[k]["media"]["cover_2d"],g["media"]["cover_2d"])
        self.assertEqual(games[k]["media"]["screenshots"],[])
        self.assertTrue(refs[k][0]["url"].startswith("https://github.com/"))
        cfg["xlenore"]["enabled"]=False;cfg["luden"]["enabled"]=False
        games,refs=make_beta(original,fixture.p,cfg)
        self.assertIsNone(games[k]["media"]["cover_2d"]);self.assertFalse(refs)
        self.assertFalse(any(s["url"]==cfg["xlenore"]["url"] for s in games[k]["sources"]))
        self.assertEqual(original,baseline)
        self.assertEqual(fixture.p["rules"][1]["status"],"pending")
    def test_exact_host(self):
        self.assertFalse(provider_url("https://raw.githubusercontent.com.evil.example/xlenore/ps2-covers/main/covers/default/SLUS-21050.jpg","xlenore","SLUS-21050","cover_2d"))
        self.assertFalse(provider_url("https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/default/SLUS-11111.jpg","xlenore","SLUS-21050","cover_2d"))

    def test_denial_overrides_enabled_previews(self):
        fixture=test_rights.RightsTests();fixture.setUp();g=fixture.g
        cfg=vr.load(vr.ROOT/"config/beta-sources.json")
        k=g["serial"]
        g["media"]["cover_2d"]=f"https://raw.githubusercontent.com/xlenore/ps2-covers/main/covers/default/{k}.jpg"
        g["sources"].append({"url":cfg["xlenore"]["url"],"provider":"xlenore","rights":"pending","fields":["media.cover_2d"]})
        g["media"]["screenshots"]=["https://raw.githubusercontent.com/Luden02/psx-ps2-opl-art-database/main/PS2/SLUS_210.50/SLUS_210.50_SCR_00.png"]
        g["sources"].append({"url":cfg["luden"]["url"],"provider":"Luden","rights":"pending","fields":["media"]})
        rules={rule["id"]:rule for rule in fixture.p["rules"]}
        rules["xlenore"]["status"]=rules["luden"]["status"]="denied"
        games,refs=make_beta({k:g},fixture.p,cfg)
        self.assertIsNone(games[k]["media"]["cover_2d"])
        self.assertFalse(refs)
        self.assertFalse(any(s["url"]==cfg["xlenore"]["url"] for s in games[k]["sources"]))
        rules["pcsx2"]["status"]="denied"
        self.assertEqual(make_beta({k:g},fixture.p,cfg),({},{}))

import copy, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import validate_rights as vr
import prepare_site as ps

class RightsTests(unittest.TestCase):
    def setUp(self):
        self.p=vr.policy(vr.ROOT/"config/source-policy.json")
        self.g={"serial":"SLUS-21050","name":"Example","region":"NTSC-U",
                "developers":["Example"],"players":{"local_max":None,"online_max":None,"total_max":None},
                "rating":{"score":None,"source":None,"votes":None},"release_date":None,
                "media":{"cover_2d":None,"cover_3d":None,"background":None,"logo":None,"screenshots":[],"video_url":None},
                "sources":[{"provider":"PCSX2","url":self.p["rules"][1]["url"],"fields":["serial","name","region"],"rights":"GPL review"},
                           {"provider":"Wikidata","url":"https://www.wikidata.org/entity/Q42","fields":["developers"],"rights":"CC0"}]}
    def test_pending_identity_blocks(self):
        report=vr.audit({self.g["serial"]:self.g},self.p)
        self.assertEqual(report["identity_approved"],0)
        self.assertEqual(report["fields"]["developers"]["approved"],1)
        self.assertEqual(vr.filtered_candidate({self.g["serial"]:self.g},self.p),{})
        with self.assertRaises(ValueError):vr.validate_game(self.g,self.p,set())
    def test_unknown_and_mixed_sources(self):
        self.g["sources"].append({"provider":"Unknown","url":"https://www.wikidata.org.evil.example/entity/Q42","fields":["developers"],"rights":"CC0"})
        self.assertEqual(vr.field_status(self.g,"developers",self.p,set())[0],"unknown_source")
    def test_media_exact_allowlist(self):
        self.g["media"]["cover_2d"]="https://example.invalid/cover.jpg"
        self.g["sources"].append({"provider":"Art","url":self.p["rules"][7]["url"],"fields":["media.cover_2d"],"rights":"test"})
        self.p["rules"][7]["status"]="approved" # synthetic unit test only
        self.assertEqual(vr.field_status(self.g,"media.cover_2d",self.p,set())[0],"media_url_pending")
        self.assertEqual(vr.field_status(self.g,"media.cover_2d",self.p,{self.g["media"]["cover_2d"]})[0],"approved")
    def test_filter_removes_pending_values(self):
        self.p["rules"][1]["status"]="approved" # synthetic unit test only
        self.g["rating"]={"score":90,"source":"Historical","votes":None}
        self.g["sources"].append({"provider":"Historical","url":self.p["rules"][6]["url"],"fields":["rating"],"rights":"pending"})
        g=vr.filtered_candidate({self.g["serial"]:self.g},self.p)[self.g["serial"]]
        self.assertIsNone(g["rating"]["score"]);self.assertEqual(g["developers"],["Example"])
        self.assertEqual(len(g["sources"]),2);self.assertEqual(self.g["rating"]["score"],90)
    def test_manual_approval_requires_evidence(self):
        self.p["rules"][1]["status"]="approved"
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"p.json";f.write_text(json.dumps(self.p))
            with self.assertRaisesRegex(ValueError,"Aprobación sin revisor"):vr.policy(f)
    def test_production_policy_hash_and_source_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for folder in ("config","data","corrections/approved"): (root/folder).mkdir(parents=True)
            f=root/"config/source-policy.json";f.write_text(json.dumps(self.p))
            c=root/"data/production-games.json";c.write_text(json.dumps({self.g["serial"]:self.g}))
            a=root/"data/production-approval.json"
            approval={"approved":True,"catalog_sha256":vr.sha(c),"approved_sources":[s["url"] for s in self.g["sources"]],"approved_media_urls":[]}
            a.write_text(json.dumps(approval))
            with patch.object(ps,"ROOT",root):
                with self.assertRaisesRegex(ValueError,"política de fuentes"):ps.production_games({"public_catalog_enabled":True})
                approval["policy_sha256"]=vr.sha(f);a.write_text(json.dumps(approval))
                with self.assertRaisesRegex(ValueError,"pending"):ps.production_games({"public_catalog_enabled":True})
    def test_production_approved_with_notice(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for folder in ("config","data","corrections/approved","licenses"): (root/folder).mkdir(parents=True)
            notice=root/"licenses/test.txt";notice.write_text("Synthetic test notice")
            self.p["rules"][1].update(status="approved",reviewed_by="Test",permission_notes="Synthetic test only",notice_file="licenses/test.txt",notice_sha256=vr.sha(notice))
            f=root/"config/source-policy.json";f.write_text(json.dumps(self.p))
            c=root/"data/production-games.json";c.write_text(json.dumps({self.g["serial"]:self.g}))
            a=root/"data/production-approval.json"
            a.write_text(json.dumps({"approved":True,"catalog_sha256":vr.sha(c),"policy_sha256":vr.sha(f),"approved_sources":[s["url"] for s in self.g["sources"]],"approved_media_urls":[]}))
            with patch.object(ps,"ROOT",root):
                self.assertEqual(len(ps.production_games({"public_catalog_enabled":True})),1)
                notice.write_text("changed")
                with self.assertRaisesRegex(ValueError,"Aviso de licencia"):ps.production_games({"public_catalog_enabled":True})
if __name__=="__main__":unittest.main()

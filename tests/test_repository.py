import json,sys,tempfile,unittest,hashlib
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import prepare_site
from catalog_v2 import Catalog

class RepositoryTests(unittest.TestCase):
    def test_demo_complete(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"site";prepare_site.prepare("demo",out)
            self.assertEqual(json.loads((out/"index.json").read_text())["mode"],"demo")
            client=Catalog(out/"v2");m=client.load()
            self.assertEqual(m["mode"],"demo");self.assertEqual(m["edition_count"],2)
            self.assertEqual(client.get("DEMO-00001",True)["players"]["total_max"],2)
            self.assertTrue((out/"assets/opc2-api-logo.png").is_file())
            self.assertTrue((out/"v2/repository-config.js").is_file())
            for v in m["files"].values():
                b=(out/"v2"/v["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(b).hexdigest(),v["sha256"])
            self.assertFalse((out/"imports").exists())
    def test_production_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"site"
            with self.assertRaisesRegex(ValueError,"PUBLICACIÓN BLOQUEADA"):
                prepare_site.prepare("production",out)
            self.assertFalse(out.exists())
    def test_correction_validation(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"site";prepare_site.prepare("demo",out)
            g=Catalog(out/"v2").get("DEMO-00001",True)
            c={"field":"players","value":4,"source":{"provider":"Example","url":"https://example.invalid/","rights":"Fictional"}}
            prepare_site.apply_correction(g,c)
            self.assertEqual(g["players"]["total_max"],4)
            prepare_site.validate_sources(g,{"https://example.invalid/"},set())
            g["media"]["cover_2d"]="https://example.invalid/not-approved.png"
            with self.assertRaises(ValueError):prepare_site.validate_sources(g,{"https://example.invalid/"},set())
if __name__=="__main__":unittest.main()

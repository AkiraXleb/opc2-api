import json,sys,tempfile,unittest,hashlib
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import prepare_site
from site_pages import write_pages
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
            self.assertIn('const MODE="demo";',(out/"v2/catalog-v2.js").read_text(encoding="utf8"))
            for v in m["files"].values():
                b=(out/"v2"/v["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(b).hexdigest(),v["sha256"])
            self.assertFalse((out/"imports").exists())
            for page in ("api.html","fuentes.html","retirada.html"):
                self.assertTrue((out/page).is_file())
                self.assertIn('href="'+page+'"',(out/"index.html").read_text(encoding="utf8"))
    def test_creators_can_opt_out_from_each_source(self):
        template=(prepare_site.ROOT/".github/ISSUE_TEMPLATE/source-removal.yml").read_text(encoding="utf8")
        self.assertIn("id: source",template)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            providers={k:{"enabled":k=="a","kind":"identity","status":"denied","credit":k,"url":f"https://example.invalid/{k}"} for k in "ab"}
            write_pages(out,"beta","owner/repo",providers=providers)
            page=(out/"fuentes.html").read_text(encoding="utf8")
            link="https://github.com/owner/repo/issues/new?template=source-removal.yml"
            self.assertIn(link+"&amp;source=https%3A%2F%2Fexample.invalid%2Fa",page)
            self.assertNotIn("example.invalid%2Fb",page)
            self.assertIn(link,(out/"retirada.html").read_text(encoding="utf8"))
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

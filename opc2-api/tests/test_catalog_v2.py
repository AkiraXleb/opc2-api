import unittest,json,tempfile,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from functools import partial
from scripts.catalog_v2 import Catalog,raw_edition,resolve
class Tests(unittest.TestCase):
    def test_real_catalog_roundtrip(self):
        root=Path("review");c=Catalog(root/"v2");m=c.load();registry=c.object("sources")
        titles={};editions={}
        for k in m["files"]:
            if k.startswith("titles/"):titles.update(c.object(k))
            elif k.startswith("editions/"):editions.update(c.object(k))
        self.assertEqual(len(editions),m["edition_count"])
        for f in (root/"games").glob("*.json"):
            for s,g in json.loads(f.read_text()).items():
                e=editions[s];t=titles[e["title_id"]]
                self.assertEqual(g,raw_edition(e,t,registry))
                res=resolve(e,t,registry,editions)
                for k in ("serial","region","release_date","name"):
                    self.assertEqual(g[k],res[k])
                if g["media"]["cover_2d"]:self.assertEqual(g["media"]["cover_2d"],res["media"]["cover_2d"])
                self.assertEqual(g["media"]["cover_3d"],res["media"]["cover_3d"])
        self.assertEqual(editions["SLES-52541"]["title_id"],editions["SLUS-20946"]["title_id"])
    def test_cached_update(self):
        root=Path("review/v2").resolve()
        class Quiet(SimpleHTTPRequestHandler):
            def log_message(self,*a):pass
        srv=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(root)))
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                c=Catalog(d);url="http://127.0.0.1:"+str(srv.server_port)
                first=c.sync(url);second=c.sync(url)
                self.assertGreater(first["downloaded"],0);self.assertEqual(second["downloaded"],0)
                self.assertEqual(second["reused"],first["downloaded"])
                self.assertEqual(c.get("SLUS-21050")["name"],"Burnout 3 - Takedown")
                srv.shutdown();self.assertEqual(Catalog(d).get("SLUS-21050",True)["serial"],"SLUS-21050")
        finally:srv.server_close()
if __name__=="__main__":unittest.main()

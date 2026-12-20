import argparse
import json
import unittest
import tempfile
from pathlib import Path
from scripts.build import build,serial,ROOT

class TestBuild(unittest.TestCase):
    def test_serial(self):
        self.assertEqual(serial("sles_525.84"),"SLES-52584")
        self.assertEqual(serial("SLUS-21050GH"),"SLUS-21050GH")
        with self.assertRaises(ValueError): serial("../file")
    def args(self,out):
        return argparse.Namespace(input=ROOT/"data/demo.yaml",enrichment=ROOT/"data/demo-enrichment.json",out=out,provider="PCSX2 Wiki",source_url="https://wiki.pcsx2.net/SLUS-21050",rights="Datos factuales de ejemplo",mode="demo",allow_media=False)
    def test_output(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"public"
            args=self.args(out)
            build(args)
            manifest=json.loads((out/"index.json").read_text())
            self.assertEqual(manifest["count"],2)
            game=json.loads((out/"games/SLUS.json").read_text())["SLUS-21050"]
            self.assertEqual(game["rating"]["score"],93)
            self.assertIsNone(game["players"]["local_max"])
            self.assertIsNone(game["media"]["video_url"])
            build(args)
            self.assertEqual(manifest,json.loads((out/"index.json").read_text()))
    def test_existing_dir(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            with self.assertRaises(ValueError):build(self.args(out))
    def test_media_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/"public"
            args=self.args(out)
            args.enrichment=Path(folder)/"patch.json"
            args.enrichment.write_text(json.dumps({"SLUS-21050":{"media":{"cover_2d":"https://example.org/image.jpg"},"sources":[{"provider":"Example","url":"https://example.org","fields":["media"],"rights":"test"}]}}))
            with self.assertRaises(ValueError):build(args)
            self.assertFalse(out.exists())

if __name__=="__main__":
    unittest.main()

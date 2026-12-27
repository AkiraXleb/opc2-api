import copy, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import public_beta
import validate_rights as rights


class PublicBetaTests(unittest.TestCase):
    def setUp(self):
        self.cfg = rights.load(ROOT / "config/beta-sources.json")
        self.profile = public_beta.load_profile()

    def test_sources_without_permission_are_excluded(self):
        selected = public_beta.select_sources(self.cfg, self.profile)
        for name in ("xlenore", "luden", "libretro-art"):
            self.assertFalse(selected[name]["enabled"])
        self.assertTrue(self.cfg["xlenore"]["enabled"])
        _, providers = public_beta.prepare({}, selected, self.profile)
        self.assertEqual(set(providers), set(self.profile["sources"]))

    def test_profile_cannot_enable_a_withdrawn_or_unknown_source(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["tom"]["enabled"] = False
        self.assertFalse(public_beta.select_sources(cfg, self.profile)["tom"]["enabled"])
        with self.assertRaises(ValueError):
            public_beta.select_sources(cfg, {"sources": ["other"]})

    def test_wording_is_public_and_keeps_pending_conditions(self):
        games = {"X": {"sources": [{"rights": "Respuesta favorable; derechos pendientes. Solo beta privada."}]}}
        public, _ = public_beta.prepare(games, {}, self.profile)
        self.assertEqual(public["X"]["sources"][0]["rights"], "Respuesta favorable; derechos pendientes.")
        self.assertIn("beta privada", games["X"]["sources"][0]["rights"])

    def test_private_content_stops_the_build(self):
        for text in ("private/respuestas.md", "someone@example.com", "D:\\OPC2api\\x", "Solo beta privada"):
            with self.subTest(text), tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / "a.json").write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    public_beta.check(Path(tmp))

    def test_production_gate_stays_closed(self):
        self.assertFalse(rights.load(ROOT / "config/project.json")["public_catalog_enabled"])


if __name__ == "__main__":
    unittest.main()

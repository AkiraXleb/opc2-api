import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_beta import preview_policy
from validate_rights import filtered_candidate, load, ROOT
from wikidata_editions import apply_evidence, identifier_serial, load_evidence, madb_package_links, record_region_matches, region_matches
import test_rights


class WikidataEditionTests(unittest.TestCase):
    def fixture(self):
        t = test_rights.RightsTests()
        t.setUp()
        game = copy.deepcopy(t.g)
        game["developers"] = []
        game["sources"] = [s for s in game["sources"] if "developers" not in s["fields"]]
        key = game["serial"]
        original = {key: game}
        p, _ = preview_policy(t.p, load(ROOT / "config/beta-sources.json"))
        filtered = filtered_candidate(original, p)
        record = {"serial": key, "qid": "Q42", "name": game["name"], "region": game["region"],
                  "platform": "PlayStation 2", "market": "North America", "fields": {
                      "developers": {"value": ["Example"], "scope": "title PS2", "confidence": "medium", "evidence": "P178"}}}
        return filtered, original, p, {"checked_on": "2026-12-20", "records": [record]}

    def test_fills_only_missing_field_and_keeps_original(self):
        games, original, p, evidence = self.fixture()
        before = copy.deepcopy(original)
        apply_evidence(games, original, p, evidence)
        g = games["SLUS-21050"]
        self.assertEqual(g["developers"], ["Example"])
        self.assertEqual(g["sources"][-1]["url"], "https://www.wikidata.org/entity/Q42")
        self.assertEqual(original, before)
        evidence["records"][0]["fields"]["developers"]["value"] = ["Other"]
        apply_evidence(games, original, p, evidence)
        self.assertEqual(g["developers"], ["Example"])

    def test_denied_and_region_mismatch(self):
        games, original, p, evidence = self.fixture()
        evidence["records"][0]["market"] = "Japan"
        with self.assertRaisesRegex(ValueError, "Identidad Wikidata"):
            apply_evidence(games, original, p, evidence)
        evidence["records"][0]["market"] = "North America"
        next(r for r in p["rules"] if r["id"] == "wikidata")["status"] = "denied"
        apply_evidence(games, original, p, evidence)
        self.assertEqual(games["SLUS-21050"]["developers"], [])
        self.assertFalse(region_matches("SLUS-21050", "NTSC-U", "Japan"))

    def test_rejects_fields_outside_cc0_scope(self):
        games, original, p, evidence = self.fixture()
        evidence["records"][0]["fields"]["rating"] = {"value": 90}
        with self.assertRaisesRegex(ValueError, "fuera del alcance"):
            apply_evidence(games, original, p, evidence)

    def test_alternative_identifier_must_be_exact_ps2_serial(self):
        self.assertEqual(identifier_serial("P7707", "https://psxdatacenter.com/psx2/games2/SLUS-21050.html"), "SLUS-21050")
        self.assertEqual(identifier_serial("P9636", "slpm62500"), "SLPM-62500")
        for value in ("https://other.example/psx2/games2/SLUS-21050.html",
                      "https://psxdatacenter.com/games/U/SLUS-21050.html",
                      "https://psxdatacenter.com/psx2/games2/SLUS-21050.html?other=1"):
            with self.assertRaises(ValueError):
                identifier_serial("P7707", value)
        with self.assertRaises(ValueError):
            identifier_serial("P9636", "slus21050")

    def test_alternative_provenance_uses_actual_property(self):
        games, original, p, evidence = self.fixture()
        evidence["records"][0]["identifier_property"] = "P7707"
        apply_evidence(games, original, p, evidence)
        self.assertIn("P7707 SLUS-21050", games["SLUS-21050"]["sources"][-1]["rights"])

    def test_withheld_conflict_preserves_evidence_without_import(self):
        games, original, p, evidence = self.fixture()
        fact = evidence["records"][0]["fields"]["developers"]
        fact.update(status="withheld", review_note="Conflicting credits")
        apply_evidence(games, original, p, evidence)
        self.assertEqual(games["SLUS-21050"]["developers"], [])
        self.assertEqual(fact["value"], ["Example"])
        fact["review_note"] = ""
        with self.assertRaisesRegex(ValueError, "suspendido sin motivo"):
            apply_evidence(games, original, p, evidence)

    def test_alternative_snapshot_requires_matching_entity_and_raw_identifier(self):
        _, _, _, evidence = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "review").mkdir()
            (root / "private").mkdir()
            (root / "review/index.json").write_text('{"catalog_version":"review"}', encoding="utf-8")
            original = root / "private/original.json"
            original.write_text('{"results":{"bindings":[]}}', encoding="utf-8")
            alternative = root / "private/alternative.json"
            raw = "https://psxdatacenter.com/psx2/games2/SLUS-21050.html"
            row = {"game": {"value": "http://www.wikidata.org/entity/Q42"}, "property": {"value": "P7707"},
                   "identifier": {"value": raw}}
            alternative.write_text(json.dumps({"results": {"bindings": [row]}}), encoding="utf-8")
            evidence.update(review_version="review", identifier_snapshot="private/original.json",
                            identifier_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                            alternative_identifier_snapshots=[{"path": "private/alternative.json", "sha256": hashlib.sha256(alternative.read_bytes()).hexdigest()}])
            evidence["records"][0].update(identifier_property="P7707", identifier_value=raw)
            source = root / "evidence.json"
            source.write_text(json.dumps(evidence), encoding="utf-8")
            self.assertEqual(load_evidence(source, root), evidence)
            evidence["records"][0]["qid"] = "Q43"
            source.write_text(json.dumps(evidence), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no respaldado"):
                load_evidence(source, root)
            alternative.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Snapshot Wikidata inválido"):
                load_evidence(source, root)

    def test_special_package_links_require_exact_ps2_release_and_market(self):
        def row(**values):
            return {key: {"value": value} for key, value in values.items()}

        wd = row(game="http://www.wikidata.org/entity/Q42", property="P7886", identifier="M123",
                 rank="http://wikiba.se/ontology#NormalRank", platform="http://www.wikidata.org/entity/Q10680")
        package = row(package="https://mediaarts-db.artmuseums.go.jp/id/M123", product="FVGK-0015",
                      platform="PlayStation 2", genre="物理パッケージ", location="東京都港区")
        expected = {("FVGK-0015", "Q42", "M123", package["package"]["value"])}
        self.assertEqual(madb_package_links([wd], [package]), expected)
        self.assertEqual(identifier_serial("P7707", "https://psxdatacenter.com/psx2/games2/FVGK-0015.html"), "FVGK-0015")
        for key, wrong in (("platform", "PlayStation"), ("genre", "Digital"), ("location", "Unknown"),
                           ("product", "FVGK-0015/0016")):
            invalid = copy.deepcopy(package)
            invalid[key] = {"value": wrong}
            self.assertEqual(madb_package_links([wd], [invalid]), set())

        record = {"serial": "FVGK-0015", "region": "NTSC-J", "market": "Japan", "fields": {
            "release_date": {"identifier_property": "P7886", "package_url": package["package"]["value"]}}}
        self.assertFalse(record_region_matches(record))
        record["special_region_evidence"] = {"serial": "FVGK-0015", "method": "madb_package", "notes": "Japanese package",
                                              "package_url": package["package"]["value"]}
        self.assertTrue(record_region_matches(record))
        record["region"] = "NTSC-U"
        self.assertFalse(record_region_matches(record))

    def test_package_evidence_loader_rejects_wrong_package_and_region(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "review").mkdir()
            (root / "private").mkdir()
            (root / "review/index.json").write_text('{"catalog_version":"review"}', encoding="utf-8")

            def snapshot(name, values):
                path = root / "private" / name
                data = {"results": {"bindings": [{k: {"value": v} for k, v in row.items()} for row in values]}}
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                return {"path": "private/" + name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

            original = snapshot("original.json", [])
            identifiers = snapshot("identifiers.json", [{"game": "http://www.wikidata.org/entity/Q42", "property": "P7886",
                "identifier": "M123", "rank": "http://wikiba.se/ontology#NormalRank", "platform": "http://www.wikidata.org/entity/Q10680"}])
            package_url = "https://mediaarts-db.artmuseums.go.jp/id/M123"
            packages = snapshot("packages.json", [{"package": package_url, "product": "FVGK-0015", "platform": "PlayStation 2",
                "genre": "物理パッケージ", "location": "東京都港区"}])
            data = {"review_version": "review", "identifier_snapshot": original["path"], "identifier_sha256": original["sha256"],
                    "madb_identifiers": identifiers, "madb_packages": packages, "records": [{"serial": "FVGK-0015", "qid": "Q42",
                    "market": "Japan", "fields": {"release_date": {"identifier_property": "P7886", "identifier_value": "M123", "package_url": package_url}}}]}
            source = root / "evidence.json"
            source.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_evidence(source, root), data)
            data["records"][0]["fields"]["release_date"]["package_url"] = "https://mediaarts-db.artmuseums.go.jp/id/M456"
            source.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no respaldado"):
                load_evidence(source, root)
            data["records"][0]["fields"]["release_date"]["package_url"] = package_url
            data["records"][0]["market"] = "North America"
            source.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no respaldado"):
                load_evidence(source, root)

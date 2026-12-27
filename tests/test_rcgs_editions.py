import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_beta import preview_policy
import rcgs_editions as rcgs
import validate_rights as rights
import evidence_fixture
import test_rights


class RCGSTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_rights.RightsTests()
        self.fixture.setUp()
        self.policy = self.fixture.p
        self.cfg = rights.load(rights.ROOT / "config/beta-sources.json")
        review = evidence_fixture.review_index()
        review.start()
        self.addCleanup(review.stop)

    def test_denial_disables_direct_and_dependent_metadata(self):
        next(r for r in self.policy["rules"] if r["id"] == "rcgs")["status"] = "denied"
        local, providers = preview_policy(self.policy, self.cfg)
        self.assertFalse(providers["rcgs"]["enabled"])
        self.assertFalse(providers["madb"]["enabled"])
        self.assertEqual(next(r for r in local["rules"] if r["id"] == "madb")["status"], "pending")
        rcgs.apply_evidence({}, {}, local, providers)

    def test_exact_edition_can_resolve_historical_conflict_but_keep_approved_value(self):
        local, providers = preview_policy(self.policy, self.cfg)
        original = copy.deepcopy(self.fixture.g)
        key = "SLPM-65000"
        original.update(serial=key, region="NTSC-J", developers=["Historical studio"])
        original["sources"] = original["sources"][:1]
        games = {key: copy.deepcopy(original)}
        game = games[key]
        game["developers"] = []
        game["release_date"] = "2002-01-02"
        game["release_date_scope"] = "regional"
        game["sources"].append({"provider": "Wikidata", "url": "https://www.wikidata.org/entity/Q123", "fields": ["release_date", "release_date_scope"], "rights": "CC0"})
        record = {"serial": key, "name": original["name"], "region": "NTSC-J", "package": "https://collection.rcgs.jp/resource/PACKAGE123",
                  "model": ["SLPM 65000"], "places": ["東京都"], "fields": {
                      "developers": {"value": ["Explicit studio"], "scope": "edition", "predicate": rcgs.PREDICATES["developers"], "historical_conflict": True},
                      "players": {"value": 4, "scope": "edition", "predicate": rcgs.PREDICATES["players"]},
                      "release_date": {"value": "2002-03-04", "scope": "regional", "predicate": rcgs.PREDICATES["release_date"]}}}
        evidence = {"review_version": evidence_fixture.REVIEW_VERSION, "checked_on": "2026-12-21", "snapshots": [], "records": [record]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "selection.json"
            path.write_text(json.dumps(evidence), encoding="utf8")
            with patch.object(rcgs, "checked_file", return_value=path):
                rcgs.apply_evidence(games, {key: original}, local, providers)
            self.assertEqual(game["developers"], ["Explicit studio"])
            self.assertEqual(game["players"]["total_max"], 4)
            self.assertEqual(game["release_date"], "2002-01-02")
            self.assertEqual(original["developers"], ["Historical studio"])
            self.assertEqual([s["fields"] for s in game["sources"] if s["provider"] == "RCGS Collection (CC0)"], [["developers"], ["players"]])
            record["model"] = ["SLPM 65001"]
            path.write_text(json.dumps(evidence), encoding="utf8")
            with patch.object(rcgs, "checked_file", return_value=path), self.assertRaisesRegex(ValueError, "Identidad o mercado"):
                rcgs.apply_evidence(games, {key: original}, local, providers)
        self.assertEqual(next(r for r in self.policy["rules"] if r["id"] == "rcgs")["status"], "pending")


    def test_followup_requires_explicit_japanese_market_for_unknown_place(self):
        local, providers = preview_policy(self.policy, self.cfg)
        key = "SLPM-65000"
        original = copy.deepcopy(self.fixture.g)
        original.update(serial=key, region="NTSC-J", developers=[])
        original["sources"] = original["sources"][:1]
        games = {key: copy.deepcopy(original)}
        record = {"serial":key, "name":original["name"], "region":"NTSC-J", "package":"https://collection.rcgs.jp/resource/PACKAGE123",
                  "model":["SLPM 65000"], "places":["[Place of publication not identified]"], "format":["NTSC J"],
                  "market_basis":"explicit_ntsc_j_format", "fields":{"players":{"value":2,"scope":"edition","predicate":rcgs.PREDICATES["players"]}}}
        evidence = {"review_version":evidence_fixture.REVIEW_VERSION,"checked_on":"2026-12-22","snapshots":[],"records":[record]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "selection.json"
            path.write_text(json.dumps(evidence), encoding="utf8")
            with patch.object(rcgs, "checked_file", return_value=path):
                rcgs.apply_evidence(games,{key:original},local,providers,review_key="followup_review")
                self.assertEqual(games[key]["players"]["total_max"],2)
                record["format"] = []
                path.write_text(json.dumps(evidence),encoding="utf8")
                with self.assertRaisesRegex(ValueError,"Identidad o mercado"):
                    rcgs.apply_evidence({key:copy.deepcopy(original)},{key:original},local,providers,review_key="followup_review")


if __name__ == "__main__":
    unittest.main()

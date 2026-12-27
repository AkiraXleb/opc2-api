import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evidence_fixture
import test_rights
from build_beta import preview_policy
import uncorroborated_editions as uncorroborated
import validate_rights as rights


class UncorroboratedTests(unittest.TestCase):
    def setUp(self):
        review = evidence_fixture.review_index()
        review.start()
        self.addCleanup(review.stop)
        fixture = test_rights.RightsTests()
        fixture.setUp()
        self.policy = fixture.p
        self.key = fixture.g["serial"]
        self.original = copy.deepcopy(fixture.g)
        self.game = copy.deepcopy(self.original)
        self.game.update(developers=[], sources=self.original["sources"][:1])
        self.options = {"providers": ["gdx", "gamedb", "psxdc"], "selections": [{}]}
        self.record = {"serial": self.key, "name": self.game["name"], "region": self.game["region"],
                       "page": f"https://psxdatacenter.com/psx2/games2/{self.key}.html", "fields": {
                           "developers": {"value": ["Studio"], "providers": ["gamedb", "psxdc"], "decision": "exact_serial", "scope": "regional"},
                           "release_date": {"value": "2002-03-04", "providers": ["gamedb"], "decision": "exact_serial", "scope": "regional"},
                           "players": {"value": 2, "providers": ["gdx"], "decision": "gdx_only", "scope": "unspecified"}}}

    def run_step(self, game=None, options=None):
        game = copy.deepcopy(game or self.game)
        local, providers = preview_policy(self.policy, rights.load(rights.ROOT / "config/beta-sources.json"))
        evidence = {"review_version": evidence_fixture.REVIEW_VERSION, "snapshots": [], "records": [self.record]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "selection.json"
            path.write_text(json.dumps(evidence), encoding="utf8")
            with patch.object(uncorroborated, "checked_file", return_value=path):
                counts = uncorroborated.apply_evidence({self.key: game}, {self.key: self.original}, local, providers,
                                                       self.options if options is None else options)
        return game, counts

    def test_values_are_added_and_labelled(self):
        game, counts = self.run_step()
        self.assertEqual(game["developers"], ["Studio"])
        self.assertEqual(game["players"]["total_max"], 2)
        self.assertEqual((game["release_date"], game["release_date_scope"]), ("2002-03-04", "regional"))
        self.assertEqual(sum(counts.values()), 3)
        self.assertEqual(len(game["sources"]), 5)
        self.assertTrue(all(s["provider"].endswith(uncorroborated.LABEL) for s in game["sources"][1:]))

    def test_existing_values_are_preserved(self):
        existing = copy.deepcopy(self.game)
        existing["players"]["total_max"] = 8
        game, counts = self.run_step(existing)
        self.assertEqual(game["players"]["total_max"], 8)
        self.assertNotIn("players", counts)

    def test_withdrawal_and_disabled_option(self):
        next(r for r in self.policy["rules"] if r["id"] == "gdx")["status"] = "denied"
        game, _ = self.run_step()
        self.assertIsNone(game["players"]["total_max"])
        self.assertEqual(game["developers"], ["Studio"])
        game, _ = self.run_step(options={})
        self.assertEqual(game, self.game)

    def test_identity_and_providers_are_checked(self):
        with self.assertRaisesRegex(ValueError, "no admitido"):
            self.run_step(options={"providers": ["luden"], "selections": [{}]})
        self.record["region"] = "PAL-E"
        with self.assertRaisesRegex(ValueError, "Identidad"):
            self.run_step()

    def test_wikidata_title_facts_need_a_valid_item(self):
        self.options["providers"] = ["wikidata"]
        self.record.update(page=None, qid="Q42", fields={
            "players": {"value": 1, "providers": ["wikidata"], "decision": "wikidata_single_player_mode", "scope": "title"}})
        game, _ = self.run_step()
        self.assertEqual(game["players"]["total_max"], 1)
        self.assertEqual(game["sources"][-1]["url"], "https://www.wikidata.org/entity/Q42")
        self.assertEqual(rights.get_rule(game["sources"][-1], self.policy)["id"], "wikidata")
        self.record["qid"] = "Q42?x=1"
        with self.assertRaisesRegex(ValueError, "Enlace"):
            self.run_step()

    def test_open_license_facts_need_their_exact_link(self):
        self.options["providers"] = ["wikipedia", "madb"]
        page = "https://ja.wikipedia.org/w/index.php?title=PlayStation_2&oldid=123"
        package = "https://mediaarts-db.artmuseums.go.jp/id/M721030"
        self.record.update(page=None, fields={
            "release_date": {"value": "2002-03-04", "providers": ["wikipedia"], "decision": "wikipedia_japanese_title", "scope": "regional", "link": page},
            "players": {"value": 2, "providers": ["madb"], "decision": "madb_product_code", "scope": "edition", "link": package}})
        game, _ = self.run_step()
        self.assertEqual((game["release_date"], game["players"]["total_max"]), ("2002-03-04", 2))
        self.assertEqual([rights.get_rule(s, self.policy)["id"] for s in game["sources"][1:]], ["wikipedia", "madb"])
        self.record["fields"]["release_date"]["link"] = "https://ja.wikipedia.org/wiki/PlayStation_2"
        with self.assertRaisesRegex(ValueError, "Enlace"):
            self.run_step()

    def test_modified_selection_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "ausente o modificada"):
            uncorroborated.checked_file({"path": "private/missing.json", "sha256": "0"})


if __name__ == "__main__":
    unittest.main()

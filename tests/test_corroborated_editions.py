import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_beta import preview_policy
import corroborated_editions as corroborated
import validate_rights as rights
import evidence_fixture
import test_rights


class CorroboratedTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_rights.RightsTests()
        self.fixture.setUp()
        self.policy = self.fixture.p
        self.cfg = rights.load(rights.ROOT / "config/beta-sources.json")
        review = evidence_fixture.review_index()
        review.start()
        self.addCleanup(review.stop)

    def test_preview_does_not_approve_uncorroborated_fields(self):
        original = copy.deepcopy(self.fixture.g)
        original["sources"][1].update(url="https://github.com/niemasd/GameDB-PS2", provider="GameDB-PS2")
        local, effective = preview_policy(self.policy, self.cfg)
        self.assertTrue(effective["gamedb"]["enabled"])
        self.assertEqual(rights.get_rule(original["sources"][1], local)["status"], "pending")
        filtered = rights.filtered_candidate({original["serial"]: original}, local)
        self.assertEqual(filtered[original["serial"]]["developers"], [])

    def test_upstream_withdrawal_disables_dependent_sources(self):
        next(r for r in self.policy["rules"] if r["id"] == "psxdc")["status"] = "denied"
        local, effective = preview_policy(self.policy, self.cfg)
        self.assertFalse(any(effective[p]["enabled"] for p in corroborated.PROVIDERS))
        corroborated.apply_evidence({}, {}, local, effective)
        self.assertEqual(next(r for r in local["rules"] if r["id"] == "psxdc")["status"], "denied")

    def test_only_selected_fields_and_active_providers_are_applied(self):
        self.cfg["gdx"]["enabled"] = False
        local, effective = preview_policy(self.policy, self.cfg)
        original = copy.deepcopy(self.fixture.g)
        original["developers"] = []
        original["sources"] = original["sources"][:1]
        key = original["serial"]
        games = {key: copy.deepcopy(original)}
        record = {"serial": key, "name": original["name"], "region": original["region"],
                  "page": f"https://psxdatacenter.com/psx2/games2/{key}.html", "original_region": "NTSC-U",
                  "fields": {"developers": {"value": ["Studio"], "providers": ["gdx", "gamedb"], "scope": "edition"},
                             "players": {"value": 2, "providers": ["gdx"], "scope": "edition"}}}
        evidence = {"review_version": evidence_fixture.REVIEW_VERSION,
                    "checked_on": "2026-12-21", "snapshots": [], "records": [record]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "selection.json"
            path.write_text(json.dumps(evidence), encoding="utf8")
            with patch.object(corroborated, "checked_file", return_value=path):
                corroborated.apply_evidence(games, {key: original}, local, effective)
        self.assertEqual(games[key]["developers"], ["Studio"])
        self.assertIsNone(games[key]["players"]["total_max"])
        self.assertEqual([rights.get_rule(s, local)["id"] for s in games[key]["sources"]], ["pcsx2", "psxdc", "gamedb"])
        self.assertEqual(original["developers"], [])
        self.assertEqual(next(r for r in self.policy["rules"] if r["id"] == "gamedb")["status"], "pending")


if __name__ == "__main__":
    unittest.main()

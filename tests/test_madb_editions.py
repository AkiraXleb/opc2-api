import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_beta import preview_policy
import madb_editions as madb
import validate_rights as rights
import test_rights


class MadbTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_rights.RightsTests()
        self.fixture.setUp()
        self.policy = self.fixture.p
        self.cfg = rights.load(rights.ROOT / "config/beta-sources.json")

    def test_local_approval_and_withdrawal(self):
        policy, effective = preview_policy(self.policy, self.cfg)
        get = lambda p: next(r for r in p["rules"] if r["id"] == "madb")
        self.assertEqual(get(self.policy)["status"], "pending")
        self.assertEqual(get(policy)["status"], "approved")
        self.assertTrue(effective["madb"]["enabled"])
        src = {"url": "https://mediaarts-db.artmuseums.go.jp/id/M123"}
        self.assertEqual(rights.get_rule(src, self.policy)["status"], "pending")
        self.assertIsNone(rights.get_rule({"url": src["url"] + "?other=1"}, policy))
        get(self.policy)["status"] = "denied"
        policy, effective = preview_policy(self.policy, self.cfg)
        self.assertFalse(effective["madb"]["enabled"])
        self.assertEqual(get(policy)["status"], "denied")
        self.assertEqual(madb.apply_evidence({}, {}, policy), {})

    def test_explicit_role_and_player_bounds(self):
        self.assertEqual(madb.player_max("オンライン時: 2-24 Players"), 24)
        self.assertEqual(madb.player_max("1‐2 Players"), 2)
        self.assertIsNone(madb.player_max("Players"))
        self.assertIsNone(madb.player_max("4-1 Players"))
        self.assertEqual(madb.developer_credit("開発: ヒューネックス株式会社"), "ヒューネックス株式会社")
        self.assertEqual(madb.developer_credit("[開発元]パオン"), "パオン")
        self.assertIsNone(madb.developer_credit("発売元: Publisher"))
        self.assertIsNone(madb.developer_credit("開発・販売 Studio 制作 Company"))

    def test_package_scope_missing_values_and_conflict(self):
        local, _ = preview_policy(self.policy, self.cfg)
        key = "SLPM-65000"
        game = copy.deepcopy(self.fixture.g)
        game.update(serial=key, name="Game", region="NTSC-J", developers=[], sources=game["sources"][:1])
        original = {key: copy.deepcopy(game)}
        games = copy.deepcopy(original)
        data = {"package": "https://mediaarts-db.artmuseums.go.jp/id/M123", "product": "SLPM 65000",
                "platform": "PlayStation 2", "genre": "物理パッケージ", "location": "東京都",
                "label": "Game", "date": "2002-01-02", "creator": "Developed by Studio",
                "dataUrl": "https://collection.rcgs.jp/resource/PACKAGE123"}
        row = lambda **values: {k: {"value": v} for k, v in {**data, **values}.items()}
        with tempfile.TemporaryDirectory() as tmp:
            packages, players = Path(tmp) / "packages.json", Path(tmp) / "players.json"
            def write(path, rows):
                path.write_text(json.dumps({"results": {"bindings": rows}}), encoding="utf8")
            write(packages, [row()])
            write(players, [row(players="1 Player"), row(players="オンライン時: 1-8 Players")])
            with patch.object(madb, "checked_file", side_effect=[packages, players]):
                report = madb.apply_evidence(games, original, local)
            self.assertEqual(games[key]["players"]["total_max"], 8)
            self.assertEqual(games[key]["developers"], ["Studio"])
            self.assertEqual(games[key]["release_date"], "2002-01-02")
            self.assertEqual(games[key]["release_date_scope"], "regional")
            self.assertEqual(report[key]["players_status"], "applied")
            self.assertEqual(len(games[key]["sources"]), 4)
            self.assertEqual(original[key], game)
            write(packages, [row(), row(package="https://mediaarts-db.artmuseums.go.jp/id/M124")])
            games = copy.deepcopy(original)
            with patch.object(madb, "checked_file", side_effect=[packages, players]):
                report = madb.apply_evidence(games, original, local)
            self.assertEqual(report[key]["status"], "ambiguous_package")
            self.assertEqual(games, original)
            write(packages, [row()])
            original[key]["release_date"] = "2003-01-02"
            with patch.object(madb, "checked_file", side_effect=[packages, players]):
                report = madb.apply_evidence(games, original, local)
            self.assertEqual(report[key]["release_date"], "historical_date_conflict")
            self.assertIsNone(games[key]["release_date"])


if __name__ == "__main__":
    unittest.main()

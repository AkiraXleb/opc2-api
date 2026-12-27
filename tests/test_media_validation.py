import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_media_http import check, must_pause
from validate_v2_media import permitted, run_http, run_trees, select_sample, summarize, url_parts


BASE = "https://raw.githubusercontent.com/xlenore/ps2-covers/main/"


class MediaValidationTests(unittest.TestCase):
    def test_paths_and_permission_gate(self):
        url = BASE + "covers/default/SLUS-21050.jpg"
        self.assertEqual(url_parts(url)[2], "covers/default/SLUS-21050.jpg")
        self.assertIsNone(url_parts(BASE + "covers/%2e%2e/test.jpg"))
        self.assertIsNone(url_parts(BASE.replace("raw.githubusercontent.com", "raw.githubusercontent.com.invalid")))
        rule = {"id": "xlenore", "status": "denied", "url": "https://github.com/xlenore/ps2-covers"}
        cfg = {"xlenore": {"enabled": True, "url": rule["url"]}}
        self.assertEqual(permitted({url: {"cover_2d"}}, {"rules": [rule]}, cfg), ({}, [url]))

    def test_sample_reproducible_and_stratified(self):
        urls = {BASE + "covers/default/A.jpg": {"cover_2d"},
                BASE + "covers/3d/A.png": {"cover_3d"}}
        self.assertEqual(set(select_sample(urls, 2)), set(urls))
        self.assertEqual(select_sample(urls, 2), select_sample(urls, 2))

    def test_head_redirect_and_rate_limit(self):
        url = BASE + "covers/default/A.jpg"
        with patch("urllib.request.build_opener") as opener:
            opener.return_value.open.side_effect = HTTPError(url, 302, "redirect", {"Location": BASE + "other.jpg"}, None)
            result = check(url)
            self.assertEqual(result["status"], "redirect")
            self.assertEqual(opener.return_value.open.call_args.args[0].get_method(), "HEAD")
            self.assertEqual(opener.return_value.open.call_count, 1)
            opener.return_value.open.side_effect = HTTPError(url, 429, "rate", {"Retry-After": "60"}, None)
            self.assertTrue(must_pause(check(url)))

    def test_truncated_tree_cannot_prove_missing_path(self):
        present, missing = BASE + "a.jpg", BASE + "b.jpg"
        index = {"paths": ["a.jpg"], "complete": False, "requests": []}
        with tempfile.TemporaryDirectory() as directory:
            with patch("validate_v2_media.tree_index", return_value=index):
                report = run_trees({present: set(), missing: set()}, Path(directory), 0)[0]
                self.assertEqual(report["path_present"], 1)
                self.assertEqual(report["path_missing"], [])
                self.assertEqual(report["unresolved"], [missing])
            index["complete"] = True
            with patch("validate_v2_media.tree_index", return_value=index):
                report = run_trees({present: set(), missing: set()}, Path(directory), 0)[0]
                self.assertEqual(report["path_missing"], [missing])
                self.assertEqual(report["unresolved"], [])

    def test_http_batch_pauses_before_next_wave(self):
        urls = [BASE + str(i) + ".jpg" for i in range(5)]
        def response(url, interval):
            if url == urls[0]:return {"url":url,"http":429,"status":"rate_limited"}
            return {"url":url,"http":200,"status":"ok"}
        with tempfile.TemporaryDirectory() as directory:
            cache=Path(directory)/"head.json"
            with patch("validate_v2_media.check_with_retry", side_effect=response) as checked:
                results, stopped=run_http(urls,cache,1,workers=3)
            self.assertEqual(len(results),3)
            self.assertEqual(checked.call_count,3)
            self.assertEqual(stopped,"provider_limit_or_access")
            self.assertTrue(cache.is_file())

    def test_summary_deduplicates_and_keeps_unprocessed_provider_pending(self):
        a,b=BASE+"a.jpg",BASE+"b.jpg"
        other="https://raw.githubusercontent.com/Luden02/psx-ps2-opl-art-database/main/PS2/a.jpg"
        tree={"catalog_version":"abc","trees":[{"repo":"xlenore/ps2-covers","ref":"main",
              "path_present":1,"path_missing":[],"unresolved":[b]}]}
        report=summarize({"catalog_version":"abc"},{a:set(),b:set(),other:set()},tree,
                         {a:{"status":"ok"},b:{"status":"ok"}})
        self.assertEqual(report["verified_union"],2)
        self.assertEqual(report["unresolved_urls"],[other])

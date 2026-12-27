import re, unittest
from pathlib import Path

HTML = (Path(__file__).parents[1] / "templates/v2/explorer.html").read_text(encoding="utf-8")


class UserCoverTests(unittest.TestCase):
    def test_no_image_address_is_shipped(self):
        self.assertNotIn("raw.githubusercontent.com", HTML)
        for name in ("cover-url-2d", "cover-url-3d"):
            self.assertNotIn(" value=", re.search(rf'<input id="{name}"[^>]*>', HTML).group(0))

    def test_notice_and_instructions_are_present(self):
        self.assertIn("https://github.com/xlenore/ps2-covers#pcsx2-setup", HTML)
        self.assertIn("no aloja, distribuye ni revisa esas imágenes", HTML)


if __name__ == "__main__":
    unittest.main()

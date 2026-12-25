import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
import re
from scripts.build_public_site import ASSETS, SOURCE, build

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.ids, self.chapters = [], set(), []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            assert attrs["id"] not in self.ids, attrs["id"]
            self.ids.add(attrs["id"])
        if tag == "button" and "data-go" in attrs:
            self.chapters.append(attrs["data-go"])
        if tag in ("a", "link", "script", "img"):
            val = attrs.get("href") or attrs.get("src")
            if val:
                self.links.append(val)

class PublicSiteTests(unittest.TestCase):
    def test_public_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = build(Path(tmp))
            html = (output / "index.html").read_text(encoding="utf-8")
            parser = Links()
            parser.feed(html)
            self.assertIn("From a spark", html)
            self.assertEqual(parser.chapters, ["0", "1", "2", "3", "4"])
            self.assertTrue({"sculpture", "world-effects", "complete-camera", "reset-demo", "export-demo"} <= parser.ids)
            self.assertNotIn("{{", html)
            self.assertNotIn("{%", html)
            self.assertIn("https://github.com/thekingisalwaystheking/Forgentric/releases/latest", parser.links)
            self.assertIn("https://thekingisalwaystheking.github.io/Forgentric/", parser.links)
            for link in parser.links:
                url = urlsplit(link)
                if not url.scheme and not url.netloc:
                    self.assertFalse(url.path.startswith("/"), link)
                    if url.path and url.path != "./":
                        self.assertTrue((output / url.path).is_file(), link)
                    if url.fragment:
                        self.assertIn(url.fragment, parser.ids, link)
            self.assertEqual({p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()},
                             set(ASSETS) | {".nojekyll"})
            for asset in ASSETS:
                self.assertEqual((SOURCE / asset).read_bytes(), (output / asset).read_bytes())
            for css in output.glob("*.css"):
                for url in re.findall(r"url\(['\"]?([^)'\"]+)", css.read_text()):
                    if not url.startswith(("data:", "http:", "https:")):
                        self.assertTrue((css.parent / url).is_file(), url)

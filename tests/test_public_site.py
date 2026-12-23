import tempfile
import unittest
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
from scripts.build_public_site import build

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.ids = [], set()
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in ("a", "link", "script"):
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
            self.assertIn("Forgentric", html)
            self.assertIn("data-go-stage", html)
            self.assertIn("demo-move", html)
            self.assertNotIn("{{", html)
            self.assertNotIn("{%", html)
            self.assertIn("https://github.com/thekingisalwaystheking/Forgentric/releases/latest", parser.links)
            for link in parser.links:
                url = urlsplit(link)
                if not url.scheme and not url.netloc:
                    self.assertFalse(url.path.startswith("/"), link)
                    if url.path and url.path != "./":
                        self.assertTrue((output / url.path).is_file(), link)
                    if url.fragment:
                        self.assertIn(url.fragment, parser.ids, link)
            self.assertEqual({p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()},
              {"index.html", ".nojekyll", "static/public.css", "static/public.js", "static/icon.svg"})

"""Render the existing public homepage without starting Flask or accessing a database."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import shutil
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("public.css", "public.js", "icon.svg")

def build(output: Path):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    static = output / "static"
    static.mkdir(exist_ok=True)
    def url_for(endpoint, **kwargs):
        if endpoint == "static":
            name = kwargs["filename"]
            if name not in ASSETS:
                raise ValueError(f"Unexpected public asset: {name}")
            return f"static/{name}"
        if endpoint in ("dashboard", "about"):
            return "./"
        raise ValueError(f"A Flask-only route was used in the public site: {endpoint}")
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(("html",)))
    html = env.get_template("landing.html").render(static_site=True, g=SimpleNamespace(user=None),
        url_for=url_for, get_flashed_messages=lambda **kwargs: [])
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / ".nojekyll").touch()
    for name in ASSETS:
        shutil.copyfile(ROOT / "static" / name, static / name)
    return output

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "pages")
    args = parser.parse_args()
    print(build(args.output))

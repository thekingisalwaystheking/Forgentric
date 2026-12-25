"""Build the public Forgentric marketing website for GitHub Pages.

The standalone V2 landing experience lives in website/. The Flask app's
templates and dashboard assets are deliberately independent of this build.
"""
from pathlib import Path
import argparse
import shutil

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "website"
ASSETS = (
    "index.html", "style.css", "experience.css", "app.js", "world.js", "favicon.svg",
    "worlds/idea.webp", "worlds/plan.webp", "worlds/team.webp", "worlds/ship.webp",
)

def build(output: Path):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        source = SOURCE / name
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (output / ".nojekyll").touch()
    return output

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "pages")
    args = parser.parse_args()
    print(build(args.output))

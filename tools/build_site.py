"""Build a copy of the game that needs no server, for GitHub Pages.

    python tools/build_site.py             build into site/
    python tools/build_site.py --publish   also commit it to the local gh-pages branch

The pages come from the same templates as the Django version. The Python files
are copied next to them and run in the browser (see static/engine_worker.js).
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
URL_PREFIX = "/AbaloneGame/"
PYTHON_FILES = ["__init__.py", "ai.py", "game_engine.py", "modes.py", "play.py"]

sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "project.settings"

import django  # noqa: E402

django.setup()

from django.template.loader import render_to_string  # noqa: E402
from django.urls import set_script_prefix  # noqa: E402

from game.modes import MODES  # noqa: E402
from game.play import describe, new_game  # noqa: E402
from home.views import home_context  # noqa: E402


def write_page(name, template, context):
    html = render_to_string(template, {**context, "in_browser": True})
    (SITE / name).write_text(html, encoding="utf-8")


def git(*args, **env):
    return subprocess.run(
        ["git", *args], cwd=ROOT, env={**os.environ, **env},
        capture_output=True, text=True, check=True,
    ).stdout.strip()


def commit_to_gh_pages():
    """Commit site/ to gh-pages without touching the current branch or its files."""
    index = {"GIT_INDEX_FILE": str(ROOT / ".git" / "gh-pages-index")}
    git("read-tree", "--empty", **index)
    git(f"--work-tree={SITE}", "add", "--all", str(SITE), **index)
    tree = git("write-tree", **index)
    previous = git("for-each-ref", "--format=%(objectname)", "refs/heads/gh-pages")
    parent = ["-p", previous] if previous else []
    message = "Publish the site from " + git("rev-parse", "--short", "HEAD")
    git("update-ref", "refs/heads/gh-pages", git("commit-tree", tree, *parent, "-m", message))
    print("Committed to gh-pages. Put it online with: git push origin gh-pages")


def main():
    set_script_prefix(URL_PREFIX)
    shutil.rmtree(SITE, ignore_errors=True)
    shutil.copytree(ROOT / "static", SITE / "static")
    (SITE / "game").mkdir()
    for name in PYTHON_FILES:
        shutil.copy(ROOT / "game" / name, SITE / "game")
    # Without this file GitHub Pages leaves out names starting with "_".
    (SITE / ".nojekyll").touch()

    write_page("index.html", "home/home.html", home_context())
    for level, mode in MODES.items():
        write_page(f"{level}.html", "game/game.html", {
            "level": level, "mode": mode, "state": describe(new_game(level)),
        })
    print(f"Built {SITE}")
    if "--publish" in sys.argv:
        commit_to_gh_pages()


if __name__ == "__main__":
    main()

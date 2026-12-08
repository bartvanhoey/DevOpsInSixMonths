"""MkDocs hook: build the weekly part of the sidebar from the repo itself.

mkdocs.yml only lists the top entries (Overview, Cheat sheet, ...). This hook
appends one section per "### Phase N: ..." heading in README.md, with one
entry per week linked under it. Each week lists, when the file exists:

- Study guide: the file the README links to
- Exercises: week-NN-exercises.md
- My notes: week-NN-notes.md
- every other .md file in the week folder, titled by its first "# " heading
  without a leading "Week N - "
- a "Walkthroughs" section with every .md file in the week's walkthroughs/
  subfolder, titled the same way

Backticks are dropped from the titles: sidebar labels are plain text, so
`code` would show its backticks.

So adding a page to a week folder, or a week to the README, needs no change
to mkdocs.yml.
"""

import re
from pathlib import Path

PHASE = re.compile(r"^### (Phase \d+: .+?)\s*$")
WEEK = re.compile(r"^- \[(Week \d+ - [^\]]+)\]\((weeks/week-(\d+)/[^)]+\.md)\)")
# The week section already says which week it is, so the sidebar drops this
# prefix from a page's heading; the page itself keeps it.
WEEK_PREFIX = re.compile(r"^Week \d+ - ")


def _title(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return WEEK_PREFIX.sub("", line[2:].strip()).replace("`", "")
    return path.stem


def build_weeks_nav(root):
    root = Path(root)
    nav = []
    phase = None
    for line in (root / "README.md").read_text(encoding="utf-8").splitlines():
        m = PHASE.match(line)
        if m:
            phase = []
            nav.append({m[1]: phase})
            continue
        m = WEEK.match(line)
        if not m or phase is None:
            continue
        title, guide, nn = m.groups()
        folder = root / "weeks" / f"week-{nn}"
        rel = f"weeks/week-{nn}"
        pages = [{"Study guide": guide}]
        for label, name in (("Exercises", f"week-{nn}-exercises.md"), ("My notes", f"week-{nn}-notes.md")):
            if (folder / name).is_file():
                pages.append({label: f"{rel}/{name}"})
        known = {Path(guide).name, f"week-{nn}-exercises.md", f"week-{nn}-notes.md"}
        for extra in sorted(folder.glob("*.md")):
            if extra.name not in known:
                pages.append({_title(extra): f"{rel}/{extra.name}"})
        walks = [
            {_title(walk): f"{rel}/walkthroughs/{walk.name}"}
            for walk in sorted((folder / "walkthroughs").glob("*.md"))
        ]
        if walks:
            pages.append({"Walkthroughs": walks})
        phase.append({title: pages})
    return nav


def on_config(config):
    root = Path(config["config_file_path"]).parent
    config["nav"] = list(config["nav"] or []) + build_weeks_nav(root)
    return config

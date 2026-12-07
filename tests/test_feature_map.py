"""FEATURE_MAP.md stays true to the tree.

Every repository path the map links to must exist, and every site template, workflow and
issue form, and every route the build writes, must be mentioned in the map. When one of
these fails, update FEATURE_MAP.md in the same pull request.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP = ROOT / "FEATURE_MAP.md"

# Folders whose every file must be named in the map.
COVERED = ["site/templates", ".github/workflows", ".github/ISSUE_TEMPLATE"]


def map_text() -> str:
    return MAP.read_text(encoding="utf-8")


def linked_paths(text: str) -> list[str]:
    """Targets of the map's Markdown links that point into the repository."""
    paths = []
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        paths.append(target.split("#", 1)[0])
    return paths


def test_map_links_to_paths():
    assert len(linked_paths(map_text())) > 50


def test_every_path_in_the_map_exists():
    missing = sorted({p for p in linked_paths(map_text()) if not (ROOT / p).exists()})
    assert not missing, f"FEATURE_MAP.md links to paths that do not exist: {missing}"


def test_every_template_workflow_and_issue_form_is_in_the_map():
    linked = {pathlib.PurePosixPath(p).as_posix() for p in linked_paths(map_text())}
    files = [p.relative_to(ROOT).as_posix()
             for folder in COVERED for p in sorted((ROOT / folder).iterdir()) if p.is_file()]
    assert files
    missing = [f for f in files if f not in linked]
    assert not missing, f"FEATURE_MAP.md does not link to: {missing}"


def test_every_route_the_build_writes_is_in_the_map(site):
    text = map_text()
    routes = []
    for path in sorted(p for p in site.rglob("*") if p.is_file()):
        rel = path.relative_to(site).as_posix()
        if rel.startswith("assets/") or rel == "index.html":
            continue  # copied static files, and the home page (the site root)
        routes.append(rel[: -len("index.html")] if rel.endswith("/index.html") else rel)
    assert routes
    missing = [r for r in routes if f"`{r}`" not in text]
    assert not missing, f"FEATURE_MAP.md does not mention these routes or build outputs: {missing}"

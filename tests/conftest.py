"""Shared fixtures: a built copy of the site, and a scratch copy of the repository to change."""
import html
import pathlib
import re
import shutil
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_site  # noqa: E402

TODAY = "2026-12-06"
COPIED = ["README.md", "CHECKLIST.md", "METHODOLOGY.md", "CORRECTIONS.md", "SECURITY.md",
          "CHANGELOG.md",
          "data", "incidents", "site", ".github/ISSUE_TEMPLATE", "LICENSES", "scripts"]


def build(root: pathlib.Path, out: pathlib.Path, today: str = TODAY, *extra: str) -> int:
    return build_site.main(["--root", str(root), "--out", str(out), "--today", today, *extra])


@pytest.fixture(scope="session")
def site(tmp_path_factory) -> pathlib.Path:
    """The site, built once from the real repository as of a fixed date."""
    out = tmp_path_factory.mktemp("site")
    assert build(ROOT, out) == 0
    return out


@pytest.fixture
def repo(tmp_path) -> pathlib.Path:
    """A scratch copy of the files the site is built from, safe to edit in a test."""
    root = tmp_path / "repo"
    for name in COPIED:
        source = ROOT / name
        target = root / name
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, target)
    return root


def page_text(path: pathlib.Path) -> str:
    """The visible text of a built page: tags removed, entities decoded, spaces collapsed."""
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


def squash(text: str) -> str:
    """Compare text ignoring spacing: tags on a page add and remove spaces around words."""
    return re.sub(r"\s+", "", text)

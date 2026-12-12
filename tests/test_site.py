"""Checks on the built site as a whole: links, page weight, and the hard rules.

The hard rules are: static only, nothing loaded from other sites, no trackers, no cookies,
no forms that post, no email addresses, and content that reads without JavaScript.
"""
import pathlib
import posixpath
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

import pytest
import yaml

from conftest import ROOT, page_text

CONFIG = yaml.safe_load((ROOT / "site/config.yaml").read_text(encoding="utf-8"))
PAGE_LIMIT = 200_000    # bytes, before compression, for a page and everything it loads


class Page(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.links: list[str] = []          # <a href>
        self.loads: list[str] = []          # scripts, stylesheets, icons, images, posters, caption tracks
        self.lazy: set[str] = set()         # video files that are not fetched until play (preload="none")
        self.ids: set[str] = set()
        self.tags: list[tuple[str, dict]] = []
        self.in_lazy_video = False
        self.feed(text)

    def handle_starttag(self, tag, attr_list):
        attrs = dict(attr_list)
        self.tags.append((tag, attrs))
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if tag in ("script", "img", "source", "video", "audio", "iframe", "embed", "track") and attrs.get("src"):
            self.loads.append(attrs["src"])
        if tag == "link" and attrs.get("rel") in ("stylesheet", "icon", "preload", "manifest") and attrs.get("href"):
            self.loads.append(attrs["href"])
        if tag == "video" and attrs.get("poster"):
            self.loads.append(attrs["poster"])
        if tag == "video":
            self.in_lazy_video = attrs.get("preload") == "none"
            if self.in_lazy_video and attrs.get("src"):
                self.lazy.add(attrs["src"])
        if tag == "source" and attrs.get("src") and self.in_lazy_video:
            self.lazy.add(attrs["src"])

    def handle_endtag(self, tag):
        if tag == "video":
            self.in_lazy_video = False


def html_files(site: pathlib.Path) -> list[pathlib.Path]:
    return sorted(site.rglob("*.html"))


def parse(path: pathlib.Path) -> Page:
    return Page(path.read_text(encoding="utf-8"))


def resolve(site: pathlib.Path, page: pathlib.Path, href: str) -> tuple[pathlib.Path, str]:
    """The file a relative link points at, and its fragment."""
    parts = urlsplit(href)
    here = page.relative_to(site).parent.as_posix()
    target = posixpath.normpath(posixpath.join(here, unquote(parts.path))) if parts.path else page.relative_to(site).as_posix()
    file = site / target
    if file.is_dir() or parts.path.endswith("/"):
        file = file / "index.html"
    return file, parts.fragment


def is_external(href: str) -> bool:
    return bool(re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I)) or href.startswith("//")


def test_every_internal_link_resolves(site):
    problems = []
    for path in html_files(site):
        if path.name == "404.html":
            continue                        # its links are absolute, checked below
        page = parse(path)
        for href in page.links + page.loads:
            if is_external(href):
                continue
            file, fragment = resolve(site, path, href)
            if not file.is_file():
                problems.append(f"{path.relative_to(site)}: {href} -> missing {file.relative_to(site)}")
            elif fragment and file.suffix == ".html" and fragment not in parse(file).ids:
                problems.append(f"{path.relative_to(site)}: {href} -> no id '{fragment}' in {file.relative_to(site)}")
    assert not problems, "\n".join(problems)


def test_404_page_links_resolve_from_any_address(site):
    """The 404 page is served at any address, so its links start at the site's root path."""
    root = urlsplit(CONFIG["base_url"]).path
    page = parse(site / "404.html")
    assert page.links and page.loads
    for href in page.links + page.loads:
        if href.startswith(CONFIG["repo_url"]) or href.startswith("#"):
            continue
        assert href.startswith(root), f"404 page link must start at the site root: {href}"
        inside = href[len(root):].split("#")[0]
        file = site / inside
        assert (file / "index.html" if file.is_dir() or inside.endswith("/") or not inside else file).is_file(), href


def test_external_links_are_https_and_known(site):
    """A link off the site is a source from the data files, a link in a document, or the repository."""
    repo = CONFIG["repo_url"]
    for path in html_files(site):
        for href in parse(path).links:
            if not is_external(href):
                continue
            assert href.startswith("https://"), f"{path.relative_to(site)}: {href}"
            if href.startswith(repo + "/blob/") or href.startswith(repo + "/tree/"):
                inside = href.split("/", 7)[7].split("#")[0]
                assert (ROOT / inside).exists(), f"{path.relative_to(site)}: {href} points at a file that is not in the repository"


def test_no_page_is_over_the_weight_limit(site):
    heaviest = 0
    for path in html_files(site):
        page = parse(path)
        total = path.stat().st_size
        for src in set(page.loads) - page.lazy:    # a preload="none" video is fetched only on play
            if path.name == "404.html":
                file = site / src[len(urlsplit(CONFIG["base_url"]).path):]
            else:
                file, _ = resolve(site, path, src)
            total += file.stat().st_size
        heaviest = max(heaviest, total)
        assert total <= PAGE_LIMIT, f"{path.relative_to(site)} loads {total} bytes"
    assert heaviest > 0


def test_nothing_is_loaded_from_another_site(site):
    for path in html_files(site):
        page = parse(path)
        for src in page.loads:
            assert not is_external(src), f"{path.relative_to(site)} loads {src}"
        for tag, attrs in page.tags:
            home_video = (tag == "video" and path == site / "index.html" and "controls" in attrs
                          and attrs.get("preload") == "none" and "autoplay" not in attrs and "loop" not in attrs)
            assert tag not in ("iframe", "embed", "object", "video", "audio") or home_video, f"{path.relative_to(site)} has <{tag}>"
            assert "style" not in attrs, f"{path.relative_to(site)}: inline style on <{tag}>"
            assert not any(name.startswith("on") for name in attrs), f"{path.relative_to(site)}: inline handler on <{tag}>"
            if tag == "script":
                assert attrs.get("src"), f"{path.relative_to(site)}: inline script"
            if tag == "form":
                assert "action" not in attrs and "method" not in attrs, f"{path.relative_to(site)}: a form that posts"
            if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
                policy = attrs["content"]
                assert "default-src 'none'" in policy and "http" not in policy and "*" not in policy
                assert "'unsafe-inline'" not in policy and "'unsafe-eval'" not in policy
    for sheet in site.rglob("*.css"):
        text = sheet.read_text(encoding="utf-8")
        assert "@import" not in text and "url(" not in text and "@font-face" not in text, sheet.name


def test_every_page_has_a_content_security_policy(site):
    for path in html_files(site):
        assert any(tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy"
                   for tag, attrs in parse(path).tags), path.relative_to(site)


def test_scripts_send_nothing_and_set_no_cookies(site):
    scripts = sorted(site.rglob("*.js"))
    assert scripts
    for script in scripts:
        text = script.read_text(encoding="utf-8")
        for word in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "document.cookie",
                     "import(", "eval(", "innerHTML", "new Image", "postMessage"):
            assert word not in text, f"{script.name} uses {word}"


def test_no_email_addresses_anywhere(site):
    # The PNG, ICO and JPEG images and the MP4 and WebP media are binary; every text file is checked.
    for path in sorted(p for p in site.rglob("*") if p.is_file() and p.suffix not in (".png", ".ico", ".jpg", ".mp4", ".webp")):
        text = path.read_text(encoding="utf-8")
        assert "mailto:" not in text, path.relative_to(site)
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text), f"{path.relative_to(site)} has an email address"
        assert "CONTACT EMAIL" not in text, f"{path.relative_to(site)} shows the email placeholder"


ANALYTICS_MARKERS = ("gtag", "googletagmanager", "google-analytics", "plausible", "umami", "matomo")


def test_no_analytics_markers_anywhere(site):
    built = sorted(p for p in site.rglob("*") if p.suffix in (".html", ".css", ".js"))
    assert built
    for path in built:
        text = path.read_text(encoding="utf-8").lower()
        for marker in ANALYTICS_MARKERS:
            assert marker not in text, f"{path.relative_to(site)} contains the analytics marker {marker!r}"


def test_pages_read_without_javascript(site):
    """The words are in the HTML itself; scripts only add the checklist memory and the filters."""
    for path in html_files(site):
        page = parse(path)
        text = page_text(path)
        assert len(text) > 300, path.relative_to(site)
        for tag, attrs in page.tags:
            if tag == "script":
                assert "defer" in attrs
    checklist = (site / "checklist/index.html").read_text(encoding="utf-8")
    assert 'class="tools needs-js" id="checklist-tools"' in checklist and "<noscript>" in checklist
    assert 'class="filters needs-js" id="provider-filters"' in (site / "providers/index.html").read_text(encoding="utf-8")
    css = (site / "assets/css/site.css").read_text(encoding="utf-8")
    assert ".needs-js { display: none; }" in css and "@media (scripting: enabled)" in css


def test_basic_page_furniture(site):
    titles = set()
    for path in html_files(site):
        text = path.read_text(encoding="utf-8")
        page = parse(path)
        assert text.startswith("<!DOCTYPE html>\n<html lang=\"en\">"), path.relative_to(site)
        metas = {attrs.get("name"): attrs.get("content") for tag, attrs in page.tags if tag == "meta"}
        assert metas.get("viewport") == "width=device-width, initial-scale=1"
        assert 50 <= len(metas.get("description", "")) <= 300, f"{path.relative_to(site)}: description length"
        title = re.search(r"<title>(.*?)</title>", text).group(1)
        assert title not in titles, f"duplicate title {title!r}"
        titles.add(title)
        assert sum(1 for tag, _ in page.tags if tag == "h1") == 1, f"{path.relative_to(site)}: needs exactly one h1"
        assert sum(1 for tag, _ in page.tags if tag == "main") == 1
        assert 'href="#main"' in text
        assert "Matthew James Sheridan and contributors" in text
        for tag, attrs in page.tags:
            if tag == "img":
                assert attrs.get("alt") is not None


def test_sitemap_lists_every_page(site):
    ns = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    locs = [e.text for e in ET.parse(site / "sitemap.xml").getroot().iter(f"{ns}loc")]
    pages = sorted(p.relative_to(site).parent.as_posix().replace(".", "") for p in site.rglob("index.html"))
    expected = sorted(CONFIG["base_url"] + (p + "/" if p else "") for p in pages)
    assert sorted(locs) == expected
    assert f"Sitemap: {CONFIG['base_url']}sitemap.xml" in (site / "robots.txt").read_text(encoding="utf-8")

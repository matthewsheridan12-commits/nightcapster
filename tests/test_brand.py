"""The logo: every page links its icons and its social-preview image, and the files exist."""
import pathlib
import struct
from html.parser import HTMLParser
from urllib.parse import urlsplit

import yaml

from conftest import ROOT

BASE_URL = yaml.safe_load((ROOT / "site/config.yaml").read_text(encoding="utf-8"))["base_url"]
STATIC = ROOT / "site/static"


class Head(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.links: list[dict] = []
        self.metas: dict[str, str] = {}
        self.brand_images: list[dict] = []
        self._in_brand = False
        self.feed(text)

    def handle_starttag(self, tag, attr_list):
        attrs = dict(attr_list)
        if tag == "link":
            self.links.append(attrs)
        elif tag == "meta":
            key = attrs.get("property") or attrs.get("name")
            if key:
                self.metas[key] = attrs.get("content", "")
        elif tag == "a" and "brand" in (attrs.get("class") or "").split():
            self._in_brand = True
        elif tag == "img" and self._in_brand:
            self.brand_images.append(attrs)

    def handle_endtag(self, tag):
        if tag == "a":
            self._in_brand = False


def png_size(path: pathlib.Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a PNG"
    return struct.unpack(">II", data[16:24])


def built_file(site: pathlib.Path, page: pathlib.Path, url: str) -> pathlib.Path:
    """The built file a URL on a page points at: absolute, root-relative (the 404 page) or relative."""
    if url.startswith(BASE_URL):
        return site / url[len(BASE_URL):]
    if url.startswith("/"):
        return site / url[len(urlsplit(BASE_URL).path):]
    return (page.parent / urlsplit(url).path).resolve()


def test_every_page_links_its_icons_and_social_image(site):
    pages = sorted(site.rglob("*.html"))
    assert pages
    for path in pages:
        head = Head(path.read_text(encoding="utf-8"))
        where = path.relative_to(site)
        icons = [link for link in head.links if "icon" in (link.get("rel") or "").split()]
        kinds = {link.get("type") or link.get("sizes") or "ico" for link in icons}
        assert "image/svg+xml" in kinds, f"{where}: no SVG favicon link"
        assert any(link.get("type") == "image/png" for link in icons), f"{where}: no PNG favicon link"
        assert any(link.get("rel") == "apple-touch-icon" for link in head.links), f"{where}: no apple-touch-icon link"
        image = head.metas.get("og:image", "")
        assert image.startswith(BASE_URL) and image.endswith(".png"), f"{where}: og:image is {image!r}"
        assert head.metas.get("twitter:image") == image, f"{where}: twitter:image differs from og:image"
        assert head.metas.get("twitter:card") == "summary_large_image"
        assert head.metas.get("og:image:alt"), f"{where}: og:image has no description"


def test_linked_icon_files_exist_in_the_built_site(site):
    checked = 0
    for path in sorted(site.rglob("*.html")):
        head = Head(path.read_text(encoding="utf-8"))
        urls = [link["href"] for link in head.links if "icon" in (link.get("rel") or "").split()]
        urls.append(head.metas["og:image"])
        for url in urls:
            file = built_file(site, path, url)
            assert file.is_file() and file.stat().st_size > 0, f"{path.relative_to(site)}: {url} is not in the built site"
            checked += 1
    assert checked > 0


def test_social_preview_is_1280_by_640_and_under_1mb(site):
    image = site / "assets/social-preview.png"
    assert png_size(image) == (1280, 640)
    assert image.stat().st_size < 1_000_000


def test_icon_sizes(site):
    for name, size in (("favicon-16x16.png", 16), ("favicon-32x32.png", 32), ("favicon-48x48.png", 48),
                       ("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)):
        assert png_size(site / "assets" / name) == (size, size), name
    ico = (site / "assets/favicon.ico").read_bytes()
    count = struct.unpack("<H", ico[4:6])[0]
    assert ico[:4] == b"\x00\x00\x01\x00" and count == 3
    assert sorted(ico[6 + 16 * i] for i in range(count)) == [16, 32, 48]


def test_header_shows_the_mark_beside_the_site_name(site):
    for path in sorted(site.rglob("*.html")):
        head = Head(path.read_text(encoding="utf-8"))
        assert len(head.brand_images) == 1, f"{path.relative_to(site)}: header mark missing"
        image = head.brand_images[0]
        # The site name is written out next to the mark, so the mark is decorative: empty alt text.
        assert image.get("alt") == "" and image.get("width") and image.get("height")
        assert image["src"].endswith("assets/logo-mark.svg")


def test_the_brand_sources_match_what_the_site_ships():
    """site/static was made from brand/ with `npm run icons`; the two SVGs it copies must not drift."""
    assert (STATIC / "favicon.svg").read_text() == (ROOT / "brand/favicon.svg").read_text()
    assert (STATIC / "logo-mark.svg").read_text() == (ROOT / "brand/mark-cream.svg").read_text()

"""The demo video on the home page: one native player, captions, a transcript, and only the site's own files."""
from test_site import Page, parse, resolve

from conftest import ROOT

VIDEO_DIR = ROOT / "site/static/video"
VIDEO_FILES = {"nightcapster-demo.mp4", "poster.jpg", "captions.vtt", "transcript.txt"}


def home(site) -> Page:
    return parse(site / "index.html")


def video_attrs(page: Page) -> dict:
    videos = [attrs for tag, attrs in page.tags if tag == "video"]
    assert len(videos) == 1, f"the home page has {len(videos)} <video> elements"
    return videos[0]


def test_the_video_files_are_in_the_repository_and_the_build():
    assert {p.name for p in VIDEO_DIR.iterdir()} == VIDEO_FILES
    assert 10_000_000 <= (VIDEO_DIR / "nightcapster-demo.mp4").stat().st_size <= 20_000_000


def test_the_build_copies_the_video_files_unchanged(site):
    for name in VIDEO_FILES:
        assert (site / "assets/video" / name).read_bytes() == (VIDEO_DIR / name).read_bytes(), name


def test_the_home_page_has_one_video_that_waits_for_the_visitor(site):
    page = home(site)
    attrs = video_attrs(page)
    assert "controls" in attrs and "playsinline" in attrs
    assert attrs.get("preload") == "none"
    for banned in ("autoplay", "loop", "muted"):
        assert banned not in attrs, f"the video has {banned}"
    assert attrs.get("poster", "").endswith("assets/video/poster.jpg")
    assert attrs.get("aria-labelledby") in page.ids or attrs.get("aria-label")
    file, _ = resolve(site, site / "index.html", attrs["poster"])
    assert file.is_file()
    sources = [a for tag, a in page.tags if tag == "source"]
    assert len(sources) == 1
    assert sources[0]["src"].endswith("assets/video/nightcapster-demo.mp4") and sources[0].get("type") == "video/mp4"
    assert resolve(site, site / "index.html", sources[0]["src"])[0].is_file()


def test_the_video_has_english_captions_on_by_default(site):
    tracks = [attrs for tag, attrs in home(site).tags if tag == "track"]
    assert len(tracks) == 1
    track = tracks[0]
    assert track.get("kind") == "captions" and track.get("srclang") == "en" and "default" in track
    assert track["src"].endswith("assets/video/captions.vtt")
    file, _ = resolve(site, site / "index.html", track["src"])
    assert file.is_file()
    assert file.read_text(encoding="utf-8").startswith("WEBVTT")


def test_the_video_section_comes_directly_after_the_hero(site):
    text = (site / "index.html").read_text(encoding="utf-8")
    hero, video = text.find('<section class="hero">'), text.find('<section class="band home-video"')
    wake = text.find('<section class="band home-wake"')
    assert 0 < hero < video < wake
    hero_end = text.index("</section>", hero) + len("</section>")
    assert "<section" not in text[hero_end:video], "another section sits between the hero and the video"
    real = text.find('<section class="band" aria-labelledby="real">')
    video_end = text.index("</section>", video) + len("</section>")
    assert "<section" not in text[video_end:real] and video_end <= real, "the video is not followed by the incident cards"


def test_the_transcript_and_the_download_link_resolve(site):
    page = home(site)
    transcript = [href for href in page.links if href.endswith("assets/video/transcript.txt")]
    download = [href for href in page.links if href.endswith("assets/video/nightcapster-demo.mp4")]
    assert len(transcript) == 1 and len(download) == 2
    assert "Read the transcript</a>" in (site / "index.html").read_text(encoding="utf-8")
    for href in transcript + download:
        assert resolve(site, site / "index.html", href)[0].is_file(), href


def test_the_note_under_the_video_has_a_visible_download_link(site):
    from html.parser import HTMLParser

    class Links(HTMLParser):
        """Every <a href> on the page, with its text, and whether it sits inside <video> or the demo note."""

        def __init__(self) -> None:
            super().__init__()
            self.links: list[dict] = []
            self.in_video = 0
            self.in_note = 0
            self.current: dict | None = None
            self.feed((site / "index.html").read_text(encoding="utf-8"))

        def handle_starttag(self, tag, attr_list):
            attrs = dict(attr_list)
            if tag == "video":
                self.in_video += 1
            if tag == "p" and "demo-note" in (attrs.get("class") or "").split():
                self.in_note += 1
            if tag == "a" and "href" in attrs:
                self.current = {"href": attrs["href"], "text": "", "in_video": self.in_video > 0, "in_note": self.in_note > 0}
                self.links.append(self.current)

        def handle_endtag(self, tag):
            if tag == "video":
                self.in_video -= 1
            if tag == "p" and self.in_note:
                self.in_note -= 1
            if tag == "a":
                self.current = None

        def handle_data(self, data):
            if self.current is not None:
                self.current["text"] += data

    links = Links().links
    mp4 = [a for a in links if a["href"].endswith("assets/video/nightcapster-demo.mp4")]
    visible = [a for a in mp4 if not a["in_video"]]
    fallback = [a for a in mp4 if a["in_video"]]
    assert len(visible) == 1, f"{len(visible)} links to the video outside <video>"
    assert visible[0]["text"].strip() == "Download the video"
    assert visible[0]["in_note"], "the visible download link is not in the note under the video"
    assert len(fallback) == 1 and fallback[0]["text"].strip() == "Download the video"
    transcript = [a for a in links if a["href"].endswith("assets/video/transcript.txt")]
    assert len(transcript) == 1 and transcript[0]["text"].strip() == "Read the transcript"
    assert transcript[0]["in_note"] and not transcript[0]["in_video"]
    note = (site / "index.html").read_text(encoding="utf-8").split('<p class="demo-note">', 1)[1].split("</p>", 1)[0]
    assert note.index("(plain text).") < note.index(">Download the video</a> (MP4, about 15 MB).") \
        < note.index("The video is one minute long and has sound and captions.")


def test_no_other_page_has_a_video(site):
    for path in sorted(site.rglob("*.html")):
        if path != site / "index.html":
            assert not any(tag in ("video", "audio", "track") for tag, _ in parse(path).tags), path.relative_to(site)


def test_the_policy_allows_the_site_own_media_and_nothing_more(site):
    for path in sorted(site.rglob("*.html")):
        policies = [a["content"] for tag, a in parse(path).tags
                    if tag == "meta" and a.get("http-equiv") == "Content-Security-Policy"]
        assert len(policies) == 1, path.relative_to(site)
        directives = [d.strip() for d in policies[0].split(";")]
        assert "default-src 'none'" in directives
        assert "media-src 'self'" in directives


def test_the_home_page_sections_are_in_this_order(site):
    import re

    text = (site / "index.html").read_text(encoding="utf-8")
    sections = re.findall(r'<section class="([^"]*)"(?: aria-labelledby="([^"]*)")?>', text)
    assert sections == [("hero", ""), ("band home-video", "demo"), ("band", "real"), ("band home-wake", "wake"),
                        ("band", "why"), ("band", "docs"), ("band", "facts")]

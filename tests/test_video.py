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


def test_the_video_section_comes_just_before_the_wake_up_call_band(site):
    text = (site / "index.html").read_text(encoding="utf-8")
    video, wake = text.find('class="band home-video"'), text.find('class="band home-wake"')
    assert 0 < video < wake
    between = text[video:text.rfind("<section", 0, wake)]
    assert "<section" not in between, "another section sits between the video and Wake-Up Call"


def test_the_transcript_and_the_download_link_resolve(site):
    page = home(site)
    transcript = [href for href in page.links if href.endswith("assets/video/transcript.txt")]
    download = [href for href in page.links if href.endswith("assets/video/nightcapster-demo.mp4")]
    assert len(transcript) == 1 and len(download) == 1
    assert "Read the transcript</a>" in (site / "index.html").read_text(encoding="utf-8")
    for href in transcript + download:
        assert resolve(site, site / "index.html", href)[0].is_file(), href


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

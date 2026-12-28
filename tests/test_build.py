"""The site and the data must say the same thing.

These tests read the built pages and compare them with the data files. They also change
the data in a scratch copy and check that the site changes with it, which is what shows
that nothing on a page is typed by hand.
"""
import html as html_lib
import json
import pathlib
import re
import xml.etree.ElementTree as ET

import pytest
import yaml

import build_site
import nc_markdown
from conftest import ROOT, build, page_text, squash

PROVIDERS = yaml.safe_load((ROOT / "data/providers.yaml").read_text(encoding="utf-8"))
INCIDENTS = yaml.safe_load((ROOT / "incidents/incidents.yaml").read_text(encoding="utf-8"))
ATOM = "{http://www.w3.org/2005/Atom}"


def prose(value) -> str:
    return squash(nc_markdown.plain_text(" ".join(str(value).split())))


# The incidents whose own 'amount' text says "about" right before the US-dollar figure in
# amount_usd, and the ones whose text does not. Listed by hand so that the build is checked
# against a reading of the data, not against itself.
ABOUT = {"2026-04-gemini-12k-tier-upgrade", "2026-04-google-cloud-18k-cloud-run", "2026-09-vertex-ai-76k-late-alert"}
EXACT = {"2026-02-gemini-82k", "2026-03-gemini-10k-maps-key", "2026-07-bedrock-14k-day"}


def big_figure(inc: dict) -> str:
    """The large US-dollar figure on an incident card, as the site should print it."""
    return ("about " if inc["id"] in ABOUT else "") + build_site.format_usd(inc["amount_usd"])


def card(html: str, anchor: str) -> str:
    m = re.search(rf'<article class="card provider" id="{anchor}".*?</article>', html, re.S)
    assert m, f"no card for {anchor}"
    return m.group(0)


@pytest.mark.parametrize("p", PROVIDERS["providers"], ids=lambda p: p["id"])
def test_provider_card_matches_data(site, p):
    html = (site / "providers/index.html").read_text(encoding="utf-8")
    block = card(html, p["id"].replace("_", "-"))
    text = squash(" ".join(__import__("html").unescape(re.sub(r"<[^>]+>", " ", block)).split()))
    assert prose(p["name"]) in text
    assert f'datetime="{p["last_verified"]}"' in block
    assert f'data-cap="{p["hard_cap"]["exists"]}"' in block
    assert f'<code>{p["hard_cap"]["exists"]}</code>' in block
    for scope in p["hard_cap"].get("scopes") or []:
        assert f"<code>{scope}</code>" in block
    wanted = [p["hard_cap"]["behavior"], p["hard_cap"].get("conditions"), p["auto_reload"]["detail"],
              p["automatic_limit_increases"]["detail"], p["enforcement_lag"]["detail"], p.get("key_scope_notes"),
              p["admin_api_read"]["detail"], p["admin_api_read"].get("note"), p["admin_api_read"].get("credential"),
              *p["verify_by_hand"], *(p.get("not_verified") or [])]
    alerts = p["alert_only_budgets"]
    wanted.append(alerts["detail"] if isinstance(alerts, dict) else alerts)
    for value in filter(None, wanted):
        assert prose(value) in text, f"{p['id']}: this text from the data file is not on the page: {value!r}"
    for status in (p["auto_reload"]["status"], p["automatic_limit_increases"]["status"],
                   p["enforcement_lag"]["status"], p["admin_api_read"]["available"]):
        assert f"<code>{status}</code>" in block
    for s in p["sources"]:
        accessed = s.get("accessed", p["last_verified"])
        assert re.search(rf'<a href="{re.escape(s["url"])}">.*?</a> <span class="read">read <time datetime="{accessed}">',
                         block), f"{p['id']}: source {s['url']} is missing or has no access date"
    # Nothing in the card is a link to somewhere the data file does not name.
    links = set(re.findall(r'href="(https://[^"]+)"', block))
    assert links == {s["url"] for s in p["sources"]}


def test_provider_page_has_every_provider_in_file_order(site):
    html = (site / "providers/index.html").read_text(encoding="utf-8")
    ids = re.findall(r'<article class="card provider" id="([^"]+)"', html)
    assert ids == [p["id"].replace("_", "-") for p in PROVIDERS["providers"]]


def test_provider_page_has_no_scores(site):
    text = page_text(site / "providers/index.html").lower()
    for word in ("score:", "grade:", "rating:", "stars", "best provider", "worst provider", "ranked #"):
        assert word not in text


@pytest.mark.parametrize("inc", INCIDENTS["incidents"], ids=lambda i: i["id"])
def test_incident_page_matches_data(site, inc):
    path = site / "incidents" / inc["id"] / "index.html"
    html = path.read_text(encoding="utf-8")
    text = squash(page_text(path))
    for key in ("amount", "date_of_incident", "date_reported", "provider", "victim_type", "cause", "outcome",
                "usual_monthly_spend", "amount_note"):
        if inc.get(key):
            assert squash(str(inc[key])) in text, f"{inc['id']}: {key} from incidents.yaml is not on the page"
    assert f"<code>{inc['evidence']}</code>" in html
    for s in inc["sources"]:
        assert re.search(rf'<a href="{re.escape(s["url"])}">.*?</a> <span class="read">read <time datetime="{s["accessed"]}">',
                         html), f"{inc['id']}: source {s['url']} is missing or has no access date"
    # Every section of the incident file is on the page.
    source = (ROOT / "incidents" / inc["file"]).read_text(encoding="utf-8")
    for heading in re.findall(r"^## (.+)$", source, re.M):
        assert squash(nc_markdown.plain_text(heading)) in text


def test_incident_library_lists_every_incident(site):
    html = (site / "incidents/index.html").read_text(encoding="utf-8")
    for inc in INCIDENTS["incidents"]:
        assert f'href="{inc["id"]}/"' in html
        assert build_site.format_usd(inc["amount_usd"]) in html


def test_home_shows_the_three_largest_incidents(site):
    html = (site / "index.html").read_text(encoding="utf-8")
    biggest = sorted(INCIDENTS["incidents"], key=lambda i: i["amount_usd"], reverse=True)[:3]
    shown = re.findall(r'<p class="figure">([^<]+)</p>', html)
    assert shown == [big_figure(i) for i in biggest]
    for inc in biggest:
        assert f'href="incidents/{inc["id"]}/"' in html
        assert squash(inc["amount"]) in squash(page_text(site / "index.html"))


def test_a_converted_dollar_figure_is_shown_as_about(site):
    """Where an incident's own amount text calls its US-dollar figure "about", the big figure says so too."""
    assert ABOUT | EXACT == {i["id"] for i in INCIDENTS["incidents"]}, "an incident was added or removed; sort it into ABOUT or EXACT"
    by_id = {i["id"]: i for i in INCIDENTS["incidents"]}
    assert "(reported as about US$12,000)" in by_id["2026-04-gemini-12k-tier-upgrade"]["amount"]
    assert "(about US$18,391.78)" in by_id["2026-04-google-cloud-18k-cloud-run"]["amount"]

    # The incident list shows every incident.
    html = (site / "incidents/index.html").read_text(encoding="utf-8")
    shown = dict(re.findall(r'<h2><a href="([^"/]+)/">[^<]*</a></h2>\s*<p class="figure small">([^<]+)</p>', html))
    assert set(shown) == set(by_id)
    for inc in INCIDENTS["incidents"]:
        assert shown[inc["id"]] == big_figure(inc), inc["id"]
        assert shown[inc["id"]].startswith("about ") == (inc["id"] in ABOUT), inc["id"]

    # The home page shows the three largest, worded the same way.
    home = (site / "index.html").read_text(encoding="utf-8")
    biggest = sorted(INCIDENTS["incidents"], key=lambda i: i["amount_usd"], reverse=True)[:3]
    assert re.findall(r'<p class="figure">([^<]+)</p>', home) == [big_figure(i) for i in biggest]
    assert {i["id"] for i in biggest} & ABOUT, "no converted figure is among the three largest any more"
    assert {i["id"] for i in biggest} & EXACT


@pytest.mark.parametrize("amount, usd, about", [
    ("about AUD 17,000 (reported as about US$12,000); the follow-up article gives $17,000", 12000, True),
    ("A$25,672.86 (about US$18,391.78) overnight, with a A$10 (about US$7) budget", 18391.78, True),
    ("A$25,672.86 (about US$18,391.78) overnight, with a A$10 (about US$7) budget", 7, True),
    ("$82,314.44 in 48 hours", 82314.44, False),
    ("$14,000 in a single day", 14000, False),
    # "about" before a different dollar figure, or before a figure in another currency, does not count.
    ("$10,138 charged to a credit card; about $3,000 then $5,000 more within minutes, per the customer", 10138, False),
    ("about A$10 (US$7)", 10, False),
    ("about A$10 (US$7)", 7, False),
    ("about US$12,000.50", 12000, False),
    ("about US$120,000", 12000, False),
    ("about $12,000", 12000, True),               # a bare dollar sign is a US dollar in this dataset
    ("roundabout US$12,000", 12000, False),
])
def test_about_is_read_from_the_amount_text(amount, usd, about):
    assert build_site.usd_is_approximate(amount, usd) is about


def test_about_follows_the_amount_text(repo, tmp_path):
    """Nothing is typed twice: take "about" out of the amount text and it leaves the big figure."""
    path = repo / "incidents/incidents.yaml"
    text = path.read_text(encoding="utf-8")
    assert "(about US$18,391.78)" in text and '"$14,000 in a single day"' in text
    text = text.replace("(about US$18,391.78)", "(US$18,391.78)").replace('"$14,000 in a single day"', '"about $14,000 in a single day"')
    path.write_text(text, encoding="utf-8")
    for name in ("2026-04-google-cloud-18k-cloud-run.md", "2026-07-bedrock-14k-day.md"):
        page = repo / "incidents" / name
        page.write_text(page.read_text(encoding="utf-8").replace("(about US$18,391.78)", "(US$18,391.78)")
                        .replace("$14,000 in a single day", "about $14,000 in a single day"), encoding="utf-8")
    out = tmp_path / "out"
    assert build(repo, out) == 0
    # The home page shows only the three largest incidents, so the $14,000 figure is checked
    # on the incident library, which lists every incident.
    figures = re.findall(r'<p class="figure(?: small)?">([^<]+)</p>', (out / "index.html").read_text(encoding="utf-8"))
    assert "US$18,391.78" in figures and "about US$18,391.78" not in figures, "index.html"
    figures = re.findall(r'<p class="figure(?: small)?">([^<]+)</p>', (out / "incidents/index.html").read_text(encoding="utf-8"))
    assert "US$18,391.78" in figures and "about US$18,391.78" not in figures, "incidents/index.html"
    assert "about US$14,000" in figures and "US$14,000" not in figures, "incidents/index.html"


def test_home_shows_version_and_dates(site):
    text = page_text(site / "index.html")
    assert f"Dataset version {PROVIDERS['dataset_version']} ({PROVIDERS['dataset_date']})" in text
    assert f"Facts last verified {PROVIDERS['verified_on']}" in text
    assert f"All {len(INCIDENTS['incidents'])} incidents" in text
    assert f"for {len(PROVIDERS['providers'])} providers" in text
    html = (site / "index.html").read_text(encoding="utf-8")
    assert 'href="checklist/"' in html and 'href="providers/"' in html


def test_checklist_has_a_box_for_every_item(site):
    source = (ROOT / "CHECKLIST.md").read_text(encoding="utf-8")
    items = re.findall(r"^- \[ \] (.+)$", source, re.M)
    html = (site / "checklist/index.html").read_text(encoding="utf-8")
    ids = re.findall(r'<input type="checkbox" id="(c-[0-9a-f]{10})"', html)
    assert len(ids) == len(items) > 0
    assert len(set(ids)) == len(ids)
    text = squash(page_text(site / "checklist/index.html"))
    for item in items:
        assert squash(nc_markdown.plain_text(item)) in text
    assert "- [ ]" not in html and "[ ] " not in page_text(site / "checklist/index.html")


def test_checklist_ids_do_not_move_when_an_item_is_added(repo, tmp_path):
    def ids(out):
        html = (out / "checklist/index.html").read_text(encoding="utf-8")
        return set(re.findall(r'id="(c-[0-9a-f]{10})"', html))
    assert build(repo, tmp_path / "a") == 0
    path = repo / "CHECKLIST.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "- [ ] **1. A hard cap", "- [ ] **0. A new first step.**\n- [ ] **1. A hard cap"), encoding="utf-8")
    assert build(repo, tmp_path / "b") == 0
    before, after = ids(tmp_path / "a"), ids(tmp_path / "b")
    assert before < after and len(after - before) == 1


def test_changes_page_and_feed(site):
    text = page_text(site / "changes/index.html")
    releases = re.findall(r"^## \[(.+?)\] - (\d{4}-\d{2}-\d{2})$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert releases
    for version, date in releases:
        assert f"Dataset version {version}" in text
        assert f'datetime="{date}"' in (site / "changes/index.html").read_text(encoding="utf-8")
    feed = ET.parse(site / "feed.xml").getroot()
    assert feed.tag == f"{ATOM}feed"
    entries = feed.findall(f"{ATOM}entry")
    assert len(entries) == len(releases)
    base = yaml.safe_load((ROOT / "site/config.yaml").read_text(encoding="utf-8"))["base_url"]
    ids = [e.find(f"{ATOM}id").text for e in entries]
    assert len(set(ids)) == len(ids) and all(i.startswith(base) for i in ids)
    for e in entries:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00Z", e.find(f"{ATOM}updated").text)
        for href in re.findall(r'href="([^"]+)"', e.find(f"{ATOM}content").text):
            assert href.startswith("https://"), f"feed link is not absolute: {href}"


def test_method_and_corrections_are_rendered(site):
    for source, page in (("METHODOLOGY.md", "method"), ("CORRECTIONS.md", "corrections")):
        text = squash(page_text(site / page / "index.html"))
        for heading in re.findall(r"^## (.+)$", (ROOT / source).read_text(encoding="utf-8"), re.M):
            assert squash(nc_markdown.plain_text(heading)) in text
    html = (site / "corrections/index.html").read_text(encoding="utf-8")
    for form in sorted((ROOT / ".github/ISSUE_TEMPLATE").glob("*.md")):
        assert f"/issues/new?template={form.name}" in html


def test_security_page_is_rendered(site):
    text = squash(page_text(site / "security" / "index.html"))
    headings = re.findall(r"^## (.+)$", (ROOT / "SECURITY.md").read_text(encoding="utf-8"), re.M)
    assert headings
    for heading in headings:
        assert squash(nc_markdown.plain_text(heading)) in text
    html = (site / "security/index.html").read_text(encoding="utf-8")
    assert "/security/advisories/new" in html
    assert squash(PRIVACY) in text


def readme_security_note() -> list[str]:
    """The paragraphs of the README's "### Security" subsection, as plain text."""
    _, body = nc_markdown.title_and_body((ROOT / "README.md").read_text(encoding="utf-8"), "README.md")
    _, sections = nc_markdown.split_sections(body)
    website = nc_markdown.find_section(sections, "The website and the weekly doc watch", "README.md")
    _, parts = nc_markdown.split_sections(website.body, level=3)
    note = nc_markdown.find_section(parts, "Security", "README.md")
    return [nc_markdown.plain_text(p) for p in re.split(r"\n\s*\n", note.body.strip()) if p.strip()]


def test_home_page_shows_the_security_note_from_the_readme(site):
    html = (site / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<h3 id="security">Security</h3>(.*?)<a class="more" href="method/">', html, re.S)
    assert m, "the Security note belongs in the facts column, before the link to the method"
    note = m.group(1)
    paragraphs = readme_security_note()
    assert len(paragraphs) >= 2
    for paragraph in paragraphs:
        assert squash(paragraph) in squash(page_text_of(note))
    assert squash(PRIVACY) in squash(page_text_of(note))
    assert 'href="security/"' in note


def test_every_footer_links_the_security_page(site):
    for path in sorted(site.rglob("*.html")):
        html = path.read_text(encoding="utf-8")
        footer = re.search(r'<ul class="footer-links">.*?</ul>', html, re.S).group(0)
        m = re.search(r'<a href="([^"]*)">Security</a>', footer)
        assert m, path.relative_to(site)
        href = m.group(1)
        if path.name == "404.html":
            assert href.endswith("/security/"), href
        else:
            target = (path.parent / href).resolve()
            assert target == (site / "security").resolve(), f"{path.relative_to(site)}: {href}"


PRIVACY = ("No cookies, no analytics, no tracking. The checklist remembers your ticks only in your own browser, "
           "and nothing is sent anywhere. The site is hosted on GitHub Pages, which keeps its own server logs "
           "under GitHub's privacy statement.")


# -- the About disclosure and the "helped me" form ----------------------------

DISCLOSURE = (
    "NightCapster is a personal project by Matthew James Sheridan. He is also a co-founder of AI Guidant, "
    "a small business that builds apps on several of the providers listed here; working out their spending "
    "limits for his own apps is what started this guide. NightCapster recommends no products, including his "
    "own. NightCapster itself takes no money from any provider. If AI Guidant receives credits or support "
    "from a provider listed here, it is noted on that provider's entry."
)
HELPED_ME_URL = "https://github.com/matthewsheridan12-commits/nightcapster/issues/new?template=helped-me.yml"
INVITATION = "Did this help you or your business? Please let me know."
HELPED_ME_LINK = re.compile(rf'<a href="{re.escape(HELPED_ME_URL)}">\s*Please let me know\s*</a>')


def page_text_of(fragment: str) -> str:
    """The visible text of a piece of a page."""
    return " ".join(html_lib.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def about_section(html: str) -> str:
    m = re.search(r'<h2 id="about">.*?</div>', html, re.S)
    assert m, "no #about section on the home page"
    return m.group(0)


def test_about_section_has_the_disclosure_word_for_word(site):
    about = about_section((site / "index.html").read_text(encoding="utf-8"))
    text = squash(page_text_of(about))
    assert squash(DISCLOSURE) in text
    assert "AIGuidant" not in text.replace(squash(DISCLOSURE), ""), "AI Guidant is named outside the disclosure"


def test_about_section_invites_a_helped_me_report(site):
    about = about_section((site / "index.html").read_text(encoding="utf-8"))
    assert squash(INVITATION) in squash(page_text_of(about))
    assert HELPED_ME_LINK.search(about)


def test_every_footer_invites_a_helped_me_report(site):
    for path in sorted(site.rglob("*.html")):
        html = path.read_text(encoding="utf-8")
        footer = re.search(r'<footer class="site-footer">.*?</footer>', html, re.S)
        assert footer, path.relative_to(site)
        assert squash(INVITATION) in squash(page_text_of(footer.group(0))), path.relative_to(site)
        assert HELPED_ME_LINK.search(footer.group(0)), path.relative_to(site)
        assert "AI Guidant" not in footer.group(0), "the full disclosure belongs in #about, not the footer"


def test_helped_me_form_is_a_valid_issue_form():
    form = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/helped-me.yml").read_text(encoding="utf-8"))
    assert form["name"] == "Did this help you or your business?"
    assert form["description"]
    fields = {f.get("id"): f for f in form["body"]}
    intro = form["body"][0]
    assert intro["type"] == "markdown"
    for words in ("public", "account numbers", "keys", "passwords", "card numbers", "Correction form"):
        assert words in intro["attributes"]["value"], words
    assert fields["what-happened"]["type"] == "textarea"
    assert fields["what-happened"]["validations"]["required"] is True
    provider = fields["provider"]
    assert provider["validations"]["required"] is False
    short_names = [p["name"].split(" (")[0] for p in PROVIDERS["providers"]]
    assert provider["attributes"]["options"] == short_names + ["Other / more than one / not sure"]
    boxes = fields["public"]["attributes"]["options"]
    assert any(b.get("required") is True and "public" in b["label"] and "only after asking me" in b["label"]
               for b in boxes)


def test_helped_me_form_is_not_in_the_corrections_list(site):
    """The corrections page lists the Markdown forms only; the footer link to this form is not that list."""
    html = (site / "corrections/index.html").read_text(encoding="utf-8")
    main = re.search(r"<main\b.*?</main>", html, re.S).group(0)
    assert "helped-me.yml" not in main


# -- change the data, and the site changes -----------------------------------


def test_changing_an_incident_changes_the_site(repo, tmp_path):
    path = repo / "incidents/incidents.yaml"
    text = path.read_text(encoding="utf-8")
    text = text.replace("amount_usd: 10138", "amount_usd: 99999").replace(
        '"$10,138 charged to a credit card;', '"$99,999 charged to a credit card;')
    path.write_text(text, encoding="utf-8")
    out = tmp_path / "out"
    assert build(repo, out) == 0
    home = (out / "index.html").read_text(encoding="utf-8")
    assert re.findall(r'<p class="figure">([^<]+)</p>', home)[0] == "US$99,999"
    assert "$99,999 charged to a credit card" in page_text(out / "incidents/2026-03-gemini-10k-maps-key/index.html")


def test_changing_a_provider_changes_the_site(repo, tmp_path):
    path = repo / "data/providers.yaml"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "scopes: [team]", "scopes: [team, galaxy]"), encoding="utf-8")
    import subprocess, sys
    subprocess.run([sys.executable, str(repo / "scripts/build_providers_md.py")], check=True, capture_output=True)
    out = tmp_path / "out"
    assert build(repo, out) == 0
    assert "<code>galaxy</code>" in card((out / "providers/index.html").read_text(encoding="utf-8"), "xai")


def test_staleness_badge_follows_the_date(repo, tmp_path):
    # Entries are verified 2026-12-06. Day 90 is 2027-03-06: not yet due. Day 91 is.
    def due(today):
        out = tmp_path / today
        assert build(repo, out, today) == 0
        html = (out / "providers/index.html").read_text(encoding="utf-8")
        return len(re.findall(r'<span class="badge due">', html)), len(re.findall(r'<span class="badge due" hidden>', html))
    count = len(PROVIDERS["providers"])
    assert due("2027-03-06") == (0, count)
    assert due("2027-03-07") == (count, 0)


def test_watch_records_show_on_the_site(repo, tmp_path):
    url = PROVIDERS["providers"][0]["sources"][0]["url"]
    watch = repo / "data/watch"
    for recorded in (watch / "sources").glob("*.json"):
        recorded.unlink()
    (watch / "sources/example.json").write_text(json.dumps({
        "url": url, "normalizer": 1, "hash": "0" * 64, "lines": [],
        "first_recorded": "2026-12-14", "last_changed": "2027-01-11"}), encoding="utf-8")
    (watch / "log.json").write_text(json.dumps({
        "schema_version": 1, "last_recorded_run": "2027-01-11",
        "events": [{"date": "2027-01-11", "url": url, "title": "Spend limits", "owners": ["provider:openai"],
                    "archive_url": "https://web.archive.org/web/20270111000000/" + url}]}), encoding="utf-8")
    out = tmp_path / "out"
    assert build(repo, out, "2027-01-20", "--watch-last-run", "2027-01-18") == 0
    block = card((out / "providers/index.html").read_text(encoding="utf-8"), "openai")
    assert 'last found a change in these source pages on <time datetime="2027-01-11">' in block
    assert "It can read 1 of the 3 pages automatically" in " ".join(block.split())
    changes = (out / "changes/index.html").read_text(encoding="utf-8")
    assert 'The doc watch last ran on <time datetime="2027-01-18">' in changes
    assert "Source page changed: OpenAI API" in changes and "web.archive.org/web/20270111000000/" in changes
    feed = ET.parse(out / "feed.xml").getroot()
    assert len(feed.findall(f"{ATOM}entry")) == 2
    assert feed.find(f"{ATOM}updated").text == "2027-01-11T00:00:00Z"


def test_no_watch_run_is_said_plainly(repo, tmp_path):
    watch = repo / "data/watch"
    for recorded in (watch / "sources").glob("*.json"):
        recorded.unlink()
    (watch / "log.json").write_text(json.dumps({
        "schema_version": 1, "last_recorded_run": None, "events": []}), encoding="utf-8")
    site = tmp_path / "site"
    assert build(repo, site) == 0
    assert "The doc watch has not recorded a run yet." in page_text(site / "changes/index.html")
    assert "has not recorded these source pages yet" in page_text(site / "providers/index.html")


def test_custom_domain_comes_from_one_value(repo, tmp_path):
    assert not (ROOT / "CNAME").exists(), "no CNAME file in the repository"
    config = repo / "site/config.yaml"
    text = config.read_text(encoding="utf-8")
    current = re.search(r'^base_url: "(.+)"$', text, re.M).group(1)
    # On a github.io address no CNAME is written.
    config.write_text(text.replace(f'base_url: "{current}"', 'base_url: "https://example.github.io/project/"'), encoding="utf-8")
    out = tmp_path / "github-io"
    assert build(repo, out) == 0
    assert not (out / "CNAME").exists()
    # The configured address is the custom domain, so its CNAME is written.
    config.write_text(text, encoding="utf-8")
    out = tmp_path / "configured"
    assert build(repo, out) == 0
    assert (out / "CNAME").read_text(encoding="utf-8") == "nightcapster.org\n"
    old = current
    config.write_text(text.replace(f'base_url: "{old}"', 'base_url: "https://billing.example.org/"'), encoding="utf-8")
    out = tmp_path / "custom"
    assert build(repo, out) == 0
    assert (out / "CNAME").read_text(encoding="utf-8") == "billing.example.org\n"
    for name in ("index.html", "sitemap.xml", "feed.xml", "robots.txt", "404.html"):
        text = (out / name).read_text(encoding="utf-8")
        assert "https://billing.example.org/" in text and old not in text


def test_templates_hold_no_figures():
    """Amounts and dates come from the data files, never from a template."""
    for path in sorted((ROOT / "site/templates").glob("*.html")):
        text = re.sub(r"\{#.*?#\}", "", path.read_text(encoding="utf-8"), flags=re.S)
        assert not re.search(r"\$\s?\d", text), f"{path.name} contains a typed amount"
        assert not re.search(r"\b(19|20)\d\d\b", text), f"{path.name} contains a typed year"

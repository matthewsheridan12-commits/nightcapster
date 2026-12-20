"""Tests for the doc watch: normalizing pages, spotting changes, and what a run does.

No test here touches the network. Pages come from tests/fixtures/watch/ or are made up
in the test, and a stand-in fetcher hands them to the watch.
"""
import datetime as dt
import json
import pathlib
import shutil

import pytest

import doc_watch as w
from conftest import ROOT

FIXTURES = ROOT / "tests/fixtures/watch"
TODAY = dt.date(2026, 12, 14)


def lines_of(name: str) -> list[str]:
    return w.normalize((FIXTURES / name).read_text(encoding="utf-8"))


# -- normalization -----------------------------------------------------------


def test_same_docs_page_read_twice_gives_the_same_hash():
    a, b = lines_of("docs-load-1.html"), lines_of("docs-load-2.html")
    assert a == b and w.page_hash(a) == w.page_hash(b)


def test_same_article_read_twice_gives_the_same_hash():
    a, b = lines_of("article-load-1.html"), lines_of("article-load-2.html")
    assert a == b and w.page_hash(a) == w.page_hash(b)


def test_an_edited_sentence_changes_the_hash():
    assert w.page_hash(lines_of("docs-load-1.html")) != w.page_hash(lines_of("docs-edited.html"))


def test_an_added_paragraph_changes_the_hash():
    assert w.page_hash(lines_of("article-load-1.html")) != w.page_hash(lines_of("article-updated.html"))


def test_the_document_text_is_kept():
    lines = lines_of("docs-load-1.html")
    assert "Spend limits" in lines
    assert "When the limit is reached, requests return HTTP 429 until the first day of the next month." in lines
    assert "$250" in lines and "$2,000" in lines
    assert "Alerts do not stop requests." in lines


def test_scripts_navigation_and_boilerplate_are_dropped():
    text = " ".join(lines_of("docs-load-1.html") + lines_of("article-load-1.html"))
    for unwanted in ("requestId", "a1b2c3", "Get started", "We use cookies", "batch API", "Was this page helpful",
                     "found this helpful", "Example Cloud, Inc", "tok-111", "Cloud bill doubles", "weekly email",
                     "comments", "12:01", "color:red"):
        assert unwanted not in text


def test_dates_go_from_short_lines_but_stay_in_sentences():
    lines = lines_of("docs-load-1.html")
    assert not any("December 2026" in line for line in lines), "the 'last updated' date should be dropped"
    assert any("take effect for all accounts on 1 March 2027" in line for line in lines)
    assert w.clean_line("Tue 3 Mar 2026 // 12:15 UTC") == ""
    assert w.clean_line("Last updated: 2026-12-01T08:30:00Z") == "Last updated:"
    assert w.clean_line("Updated December 3, 2026") == "Updated"
    assert w.clean_line("Posted 3 hours ago by Staff") == "Posted by Staff"
    assert w.clean_line("5 min read") == ""
    assert w.clean_line("© 2024-2026 Example") == "Example"


def test_a_changed_date_inside_a_sentence_is_a_change():
    page = (FIXTURES / "docs-load-1.html").read_text(encoding="utf-8")
    assert w.page_hash(w.normalize(page)) != w.page_hash(w.normalize(page.replace("1 March 2027", "1 June 2027")))


def test_a_changed_amount_is_a_change():
    page = (FIXTURES / "docs-load-1.html").read_text(encoding="utf-8")
    assert w.page_hash(w.normalize(page)) != w.page_hash(w.normalize(page.replace("$2,000", "$20,000")))


def test_a_page_that_needs_javascript_has_no_text():
    assert lines_of("app-shell.html") == []


def test_a_wrapper_with_a_boilerplate_class_does_not_swallow_the_document():
    body = "<p>" + "The limit stops requests when spend reaches the amount you set. " * 10 + "</p>"
    page = f'<body><div class="layout with-sidebar"><div class="sidebar">Menu</div><main>{body}</main></div></body>'
    lines = w.normalize(page)
    assert len(lines) == 1 and lines[0].startswith("The limit stops requests")


def test_broken_markup_does_not_stop_the_reader():
    lines = w.normalize("<main><p>One<p>Two<li>Three</main><div>after</div>")
    assert "One" in lines and "Two" in lines and "Three" in lines


def test_entities_and_spacing_are_normalized():
    assert w.normalize("<p>Caps &amp;   limits\n are&nbsp;here</p>") == ["Caps & limits are here"]


# -- diff --------------------------------------------------------------------


def test_diff_shows_new_lines_and_counts_removed_ones():
    old, new = lines_of("docs-load-1.html"), lines_of("docs-edited.html")
    excerpt = w.diff_excerpt([w.line_hash(line) for line in old], new)
    assert excerpt["added"] == ["When the limit is reached, requests return HTTP 429 until you raise the limit "
                                "or the first day of the next month."]
    assert excerpt["added_count"] == 1 and excerpt["removed_count"] == 1


def test_diff_of_identical_pages_is_empty():
    lines = lines_of("article-load-1.html")
    assert w.diff_excerpt([w.line_hash(line) for line in lines], lines) == {"added": [], "added_count": 0, "removed_count": 0}


def test_diff_excerpt_is_short():
    new = [f"line {n} " + "x" * 500 for n in range(30)]
    excerpt = w.diff_excerpt([], new)
    assert len(excerpt["added"]) == 8 and excerpt["added_count"] == 30
    assert all(len(line) <= 300 for line in excerpt["added"])


# -- a run, with a stand-in for the network ----------------------------------


class FakeFetcher:
    """Hands out prepared pages and counts every request."""

    def __init__(self, pages: dict) -> None:
        self.pages = pages              # url -> html, an HTTP status, or a list of these to give in turn
        self.requests: list[str] = []
        self.robots_blocked: set[str] = set()
        self.slept: list[float] = []
        self.user_agent = "test"

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)

    def allowed(self, url: str):
        return url not in self.robots_blocked, 0.0

    def fetch(self, url: str, extra_wait: float = 0.0) -> w.Fetched:
        self.requests.append(url)
        page = self.pages[url]
        if isinstance(page, list):
            page = page.pop(0) if len(page) > 1 else page[0]
        if isinstance(page, int):
            return w.Fetched(page, url)
        return w.Fetched(200, url, page.encode("utf-8"), "text/html; charset=utf-8")


def make_page(text: str) -> str:
    filler = "This paragraph is here so that the page has enough readable text to be watched. " * 6
    return f"<html><body><main><h1>Billing</h1><p>{text}</p><p>{filler}</p></main></body></html>"


@pytest.fixture
def repo(tmp_path) -> pathlib.Path:
    root = tmp_path / "repo"
    for name in ("data", "incidents", "site"):
        shutil.copytree(ROOT / name, root / name)
    shutil.rmtree(root / "data/watch/sources")
    (root / "data/watch/sources").mkdir()
    return root


@pytest.fixture
def pages(repo) -> dict:
    sources, _ = w.collect_sources(repo)
    return {s.url: make_page(f"Facts for {s.url}") for s in sources}


def archive_stub(fetcher, url):
    return "https://web.archive.org/web/20261221000000/" + url


def by_url(report: dict) -> dict:
    return {r["url"]: r for r in report["results"]}


def test_sources_come_from_both_data_files(repo):
    sources, owners = w.collect_sources(repo)
    urls = [s.url for s in sources]
    assert len(urls) == len(set(urls)) > 40
    assert sum(1 for o in owners if o.startswith("provider:")) == 14
    assert sum(1 for o in owners if o.startswith("incident:")) == 5
    shared = next(s for s in sources if s.url.endswith("/5239160"))
    assert shared.owners == ["provider:google", "incident:2026-03-gemini-10k-maps-key", "incident:2026-04-gemini-12k-tier-upgrade"]


def test_first_run_records_every_page_and_raises_no_alarm(repo, pages):
    fetcher = FakeFetcher(pages)
    report = w.run(repo, TODAY, fetcher, archive=archive_stub)
    assert {r["status"] for r in report["results"]} == {"recorded"}
    assert len(list((repo / "data/watch/sources").glob("*.json"))) == len(pages)
    log = json.loads((repo / "data/watch/log.json").read_text(encoding="utf-8"))
    assert log["last_recorded_run"] == "2026-12-14" and log["events"] == []
    record = w.load_record(repo, next(iter(pages)))
    assert record["first_recorded"] == "2026-12-14" and record["last_changed"] is None
    assert len(record["hash"]) == 64 and record["lines"]
    assert "Facts for" not in json.dumps(record), "the record keeps hashes, not the page's words"


def test_an_unchanged_page_costs_one_request_and_writes_nothing(repo, pages):
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    before = {p.name: p.read_text() for p in (repo / "data/watch").rglob("*.json")}
    fetcher = FakeFetcher(pages)
    report = w.run(repo, TODAY + dt.timedelta(days=7), fetcher, archive=archive_stub)
    assert {r["status"] for r in report["results"]} == {"unchanged"}
    assert sorted(fetcher.requests) == sorted(pages), "exactly one request per URL"
    assert report["wrote"] is False
    assert before == {p.name: p.read_text() for p in (repo / "data/watch").rglob("*.json")}


def test_a_changed_page_is_reported_recorded_and_archived(repo, pages):
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    url = "https://console.groq.com/docs/spend-limits"
    pages[url] = make_page("The monthly limit now also blocks batch requests.")
    fetcher = FakeFetcher(pages)
    report = w.run(repo, dt.date(2026, 12, 21), fetcher, archive=archive_stub)
    result = by_url(report)[url]
    assert result["status"] == "changed"
    assert result["excerpt"]["added"] == ["The monthly limit now also blocks batch requests."]
    assert result["excerpt"]["removed_count"] == 1
    assert result["archive_url"] == "https://web.archive.org/web/20261221000000/" + url
    assert fetcher.requests.count(url) == 2, "a page that looks changed is read a second time to be sure"
    assert sum(1 for r in report["results"] if r["status"] == "unchanged") == len(pages) - 1
    record = w.load_record(repo, url)
    assert record["last_changed"] == "2026-12-21" and record["first_recorded"] == "2026-12-14"
    log = json.loads((repo / "data/watch/log.json").read_text(encoding="utf-8"))
    assert log["events"] == [{"date": "2026-12-21", "url": url, "title": "Spend Limits (GroqDocs)",
                              "owners": ["provider:groq"], "archive_url": result["archive_url"]}]
    # The data files themselves are never touched.
    assert (repo / "data/providers.yaml").read_text() == (ROOT / "data/providers.yaml").read_text()
    # The next run sees the new version as normal.
    assert by_url(w.run(repo, dt.date(2026, 12, 28), FakeFetcher(pages), archive=archive_stub))[url]["status"] == "unchanged"


def test_a_page_that_differs_on_every_load_raises_no_alarm(repo, pages):
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    url = "https://openrouter.ai/docs/faq"
    before = w.load_record(repo, url)
    pages[url] = [make_page("Visitor number 1001"), make_page("Visitor number 1002")]
    report = w.run(repo, dt.date(2026, 12, 21), FakeFetcher(pages), archive=archive_stub)
    assert by_url(report)[url]["status"] == "unstable"
    assert w.load_record(repo, url) == before
    assert json.loads((repo / "data/watch/log.json").read_text())["events"] == []


def test_broken_blocked_and_unreadable_pages(repo, pages):
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    gone, blocked, shell, down, robots = (
        "https://docs.mistral.ai/admin/billing-usage/limits", "https://help.openai.com/en/articles/8264644-how-can-i-set-up-prepaid-billing",
        "https://docs.grok.com/console/billing", "https://replicate.com/docs/topics/billing", "https://docs.perplexity.ai/docs/resources/faq")
    pages[gone], pages[blocked], pages[down] = 404, 403, 503
    pages[shell] = (FIXTURES / "app-shell.html").read_text(encoding="utf-8")
    fetcher = FakeFetcher(pages)
    fetcher.robots_blocked.add(robots)
    report = w.run(repo, dt.date(2026, 12, 21), fetcher, archive=archive_stub)
    results = by_url(report)
    assert results[gone]["status"] == "broken" and results[gone]["detail"] == "HTTP 404"
    assert results[blocked]["status"] == "blocked"
    assert results[shell]["status"] == "thin"
    assert results[down]["status"] == "error"
    assert results[robots]["status"] == "robots" and robots not in fetcher.requests
    assert report["wrote"] is False, "a page that cannot be read keeps its old record"
    assert w.load_record(repo, gone)["last_changed"] is None


def test_gone_is_broken_too(repo, pages):
    url = next(iter(pages))
    pages[url] = 410
    assert by_url(w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub))[url]["status"] == "broken"


def test_dry_run_writes_nothing(repo, pages):
    (repo / "data/watch/log.json").write_text(json.dumps({
        "schema_version": 1, "last_recorded_run": None, "events": []}), encoding="utf-8")
    report = w.run(repo, TODAY, FakeFetcher(pages), dry_run=True, archive=archive_stub)
    assert {r["status"] for r in report["results"]} == {"recorded"}
    assert list((repo / "data/watch/sources").glob("*.json")) == []
    assert json.loads((repo / "data/watch/log.json").read_text())["last_recorded_run"] is None


def test_new_normalizer_rules_re_record_without_an_alarm(repo, pages, monkeypatch):
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    monkeypatch.setattr(w, "NORMALIZER_VERSION", w.NORMALIZER_VERSION + 1)
    report = w.run(repo, dt.date(2026, 12, 21), FakeFetcher(pages), archive=archive_stub)
    assert {r["status"] for r in report["results"]} == {"rerecorded"}
    assert json.loads((repo / "data/watch/log.json").read_text())["events"] == []
    assert w.load_record(repo, next(iter(pages)))["last_changed"] is None


def test_records_for_pages_no_longer_cited_are_removed(repo, pages):
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    stray = repo / "data/watch/sources/old-page-00000000.json"
    stray.write_text("{}", encoding="utf-8")
    w.run(repo, dt.date(2026, 12, 21), FakeFetcher(pages), archive=archive_stub)
    assert not stray.exists()


def test_reverify_due_after_ninety_days(repo):
    _, owners = w.collect_sources(repo)
    assert w.reverify_due(owners, dt.date(2027, 3, 6)) == []           # day 90
    due = w.reverify_due(owners, dt.date(2027, 3, 7))                   # day 91
    assert len(due) == len(owners) and due[0]["age_days"] == 91


def test_the_site_reads_what_the_watch_writes(repo, pages, tmp_path):
    """The watch's files and the site build must agree on their format."""
    import build_site
    for name in ("README.md", "CHECKLIST.md", "METHODOLOGY.md", "CORRECTIONS.md", "SECURITY.md", "CHANGELOG.md"):
        shutil.copy(ROOT / name, repo / name)
    shutil.copytree(ROOT / ".github/ISSUE_TEMPLATE", repo / ".github/ISSUE_TEMPLATE")
    w.run(repo, TODAY, FakeFetcher(pages), archive=archive_stub)
    url = "https://console.groq.com/docs/spend-limits"
    pages[url] = make_page("A new rule.")
    w.run(repo, dt.date(2026, 12, 21), FakeFetcher(pages), archive=archive_stub)
    out = tmp_path / "out"
    assert build_site.main(["--root", str(repo), "--out", str(out), "--today", "2026-12-22"]) == 0
    providers = (out / "providers/index.html").read_text(encoding="utf-8")
    assert 'last found a change in these source pages on <time datetime="2026-12-21">' in providers
    assert 'found no change in these source pages since it first recorded them on <time datetime="2026-12-14">' in providers
    changes = (out / "changes/index.html").read_text(encoding="utf-8")
    assert "Source page changed: Groq (GroqCloud)" in changes
    assert 'The doc watch last ran on <time datetime="2026-12-21">' in changes


# -- the real fetcher's manners (no network: its one network call is replaced) -


def test_fetcher_says_who_it_is():
    fetcher = w.Fetcher("https://github.com/example/repo")
    assert fetcher.user_agent.startswith("NightCapster-DocWatch/")
    assert "https://github.com/example/repo" in fetcher.user_agent


def test_fetcher_retries_with_backoff_then_gives_up(monkeypatch):
    slept = []
    fetcher = w.Fetcher("https://github.com/example/repo", sleep=slept.append)
    answers = [w.Fetched(503, "u"), w.Fetched(None, "u", error="timeout"), w.Fetched(200, "u", b"ok")]
    monkeypatch.setattr(fetcher, "_get", lambda url: answers.pop(0))
    assert fetcher.fetch("https://example.org/a").status == 200
    assert [s for s in slept if s >= 5] == [5.0, 15.0]
    always_down = w.Fetcher("https://github.com/example/repo", sleep=slept.append)
    calls = []
    monkeypatch.setattr(always_down, "_get", lambda url: calls.append(url) or w.Fetched(500, url))
    assert always_down.fetch("https://example.org/b").status == 500
    assert len(calls) == w.ATTEMPTS


def test_fetcher_does_not_retry_a_missing_page(monkeypatch):
    fetcher = w.Fetcher("https://github.com/example/repo", sleep=lambda s: None)
    calls = []
    monkeypatch.setattr(fetcher, "_get", lambda url: calls.append(url) or w.Fetched(404, url))
    assert fetcher.fetch("https://example.org/missing").status == 404
    assert len(calls) == 1


def test_fetcher_waits_between_requests_to_one_site(monkeypatch):
    slept = []
    fetcher = w.Fetcher("https://github.com/example/repo", sleep=slept.append)
    monkeypatch.setattr(fetcher, "_get", lambda url: w.Fetched(200, url, b"ok"))
    fetcher.fetch("https://example.org/a")
    fetcher.fetch("https://example.org/b")
    fetcher.fetch("https://other.example/c")
    assert len(slept) == 1 and 0 < slept[0] <= w.SAME_HOST_WAIT


@pytest.mark.parametrize("robots, expected", [
    ("User-agent: *\nDisallow: /private/\n", (True, False)),
    ("User-agent: NightCapster-DocWatch\nDisallow: /\n", (False, False)),
    ("User-agent: *\nDisallow:\n", (True, True)),
])
def test_fetcher_obeys_robots_txt(monkeypatch, robots, expected):
    fetcher = w.Fetcher("https://github.com/example/repo", sleep=lambda s: None)
    asked = []
    monkeypatch.setattr(fetcher, "_get", lambda url: asked.append(url) or w.Fetched(200, url, robots.encode(), "text/plain"))
    assert (fetcher.allowed("https://example.org/docs/a")[0], fetcher.allowed("https://example.org/private/b")[0]) == expected
    assert asked == ["https://example.org/robots.txt"], "robots.txt is read once per site"


def test_no_robots_file_means_allowed_but_an_unreachable_one_means_stop(monkeypatch):
    missing = w.Fetcher("https://github.com/example/repo", sleep=lambda s: None)
    monkeypatch.setattr(missing, "_get", lambda url: w.Fetched(404, url))
    assert missing.allowed("https://example.org/docs")[0] is True
    down = w.Fetcher("https://github.com/example/repo", sleep=lambda s: None)
    monkeypatch.setattr(down, "_get", lambda url: w.Fetched(503, url))
    assert down.allowed("https://example.org/docs")[0] is False


# -- issues ------------------------------------------------------------------


class FakeGitHub:
    def __init__(self) -> None:
        self.issues: list[dict] = []
        self.comments: list[tuple[int, str]] = []
        self.labels: set[str] = set()

    def ensure_label(self, name, color, description):
        self.labels.add(name)

    def open_issues(self, label):
        return [i for i in self.issues if i["state"] == "open" and label in i["labels"]]

    def create(self, title, body, labels):
        issue = {"number": len(self.issues) + 1, "title": title, "body": body, "labels": labels, "state": "open"}
        self.issues.append(issue)
        return issue

    def comment(self, number, body):
        self.comments.append((number, body))

    def edit(self, number, **fields):
        self.issues[number - 1].update(fields)


def report_with(repo, **statuses) -> dict:
    """A run report in which the named pages have the given status."""
    sources, owners = w.collect_sources(repo)
    results = []
    for s in sources:
        r = w.Result(s.url, s.title, s.owners, "unchanged", 200)
        if s.url in statuses.values():
            r.status = next(k for k, v in statuses.items() if v == s.url)
            if r.status == "changed":
                r.excerpt = {"added": ["New line with ~~~ and @someone and [a link](https://example.org)"],
                             "added_count": 1, "removed_count": 2}
            if r.status == "broken":
                r.detail = "HTTP 404"
        results.append(w.asdict(r))
    return {"date": "2026-12-21", "dry_run": False, "wrote": True, "results": results,
            "reverify_due": [], "owners": owners}


GROQ = "https://console.groq.com/docs/spend-limits"


def test_a_change_opens_one_issue_per_entry_then_comments(repo):
    gh = FakeGitHub()
    report = report_with(repo, changed=GROQ)
    w.sync_issues(gh, report)
    assert gh.labels == {"doc-changed", "broken-source", "reverify-due"}
    assert len(gh.issues) == 1
    issue = gh.issues[0]
    assert issue["labels"] == ["doc-changed"] and issue["title"] == "Source page changed: Groq (GroqCloud)"
    assert GROQ in issue["body"] and "2026-12-21" in issue["body"]
    assert "https://web.archive.org/save/" + GROQ in issue["body"], "no snapshot: the issue says how to save one"
    assert "data/providers.yaml" in issue["body"] and "never edits the facts" in issue["body"]
    w.sync_issues(gh, report)
    assert len(gh.issues) == 1 and len(gh.comments) == 1 and gh.comments[0][0] == 1


def test_text_from_another_site_cannot_act_as_markdown(repo):
    gh = FakeGitHub()
    w.sync_issues(gh, report_with(repo, changed=GROQ))
    body = gh.issues[0]["body"]
    start = body.index("~~~~text\n")
    end = body.index("\n~~~~", start + 1)
    quoted = body[start:end]
    assert "@someone" in quoted and "[a link]" in quoted, "the excerpt stays inside the code fence"
    assert "~~~" not in quoted[len("~~~~text\n"):], "the excerpt cannot close the fence"


def test_an_archive_link_goes_in_the_issue(repo):
    report = report_with(repo, changed=GROQ)
    for r in report["results"]:
        if r["url"] == GROQ:
            r["archive_url"] = "https://web.archive.org/web/20261221000000/" + GROQ
    gh = FakeGitHub()
    w.sync_issues(gh, report)
    assert "**Archived copy of the new version:** https://web.archive.org/web/20261221000000/" + GROQ in gh.issues[0]["body"]


def test_a_shared_source_opens_an_issue_for_each_entry_that_cites_it(repo):
    gh = FakeGitHub()
    url = "https://www.theregister.com/ai-ml/2026/05/13/google-users-fight-for-refunds-as-unauthorized-api-usage-bills-soar/5239160"
    w.sync_issues(gh, report_with(repo, changed=url))
    assert len(gh.issues) == 3


def test_a_broken_link_opens_an_issue_and_closes_it_when_fixed(repo):
    gh = FakeGitHub()
    w.sync_issues(gh, report_with(repo, broken=GROQ))
    assert [i["labels"] for i in gh.issues] == [["broken-source"]]
    assert "HTTP 404" in gh.issues[0]["body"] and GROQ in gh.issues[0]["body"]
    w.sync_issues(gh, report_with(repo, broken=GROQ))
    assert len(gh.issues) == 1 and gh.comments == [], "the same broken link is not reported twice"
    w.sync_issues(gh, report_with(repo))
    assert gh.issues[0]["state"] == "closed" and len(gh.comments) == 1


def test_reverify_due_issues_open_once_and_close_when_fresh(repo):
    gh = FakeGitHub()
    report = report_with(repo)
    _, owners = w.collect_sources(repo)
    report["reverify_due"] = w.reverify_due(owners, dt.date(2027, 3, 7))
    w.sync_issues(gh, report)
    assert len(gh.issues) == 19 and all(i["labels"] == ["reverify-due"] for i in gh.issues)
    assert "last verified on 2026-12-06, 91 days" in gh.issues[0]["body"]
    w.sync_issues(gh, report)
    assert len(gh.issues) == 19
    report["reverify_due"] = []
    w.sync_issues(gh, report)
    assert all(i["state"] == "closed" for i in gh.issues)


def test_unreadable_pages_open_no_issue_but_are_listed_in_the_summary(repo):
    gh = FakeGitHub()
    report = report_with(repo, thin=GROQ, blocked="https://openrouter.ai/docs/faq")
    assert w.sync_issues(gh, report) == []
    assert gh.issues == [] and gh.comments == []
    text = w.summary_markdown(report)
    heading = "### Source pages the doc watch cannot read (2)"
    assert heading in text
    listed = text[text.index(heading):]
    assert "| " + GROQ + " | thin |" in listed and "| https://openrouter.ai/docs/faq | blocked |" in listed
    assert "re-checked by hand at each re-verification" in listed


def test_summary_says_when_every_page_could_be_read(repo):
    assert "Every source page could be read." in w.summary_markdown(report_with(repo))


def test_nothing_found_means_no_issues(repo):
    gh = FakeGitHub()
    assert w.sync_issues(gh, report_with(repo)) == []
    assert gh.issues == []


def test_summary_lists_every_page(repo):
    text = w.summary_markdown(report_with(repo, changed=GROQ))
    assert "1 changed" in text and "| changed | 200 | " + GROQ in text

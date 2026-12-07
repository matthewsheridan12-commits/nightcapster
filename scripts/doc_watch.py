#!/usr/bin/env python3
"""Doc watch: notice when a cited source page changes, breaks, or is due a re-check.

Once a week this reads every source URL in data/providers.yaml and
incidents/incidents.yaml, turns each page into plain readable text, and compares a hash
of that text with the one stored in data/watch/. It never edits the facts. When a page
has changed it writes the new hash and reports the change, so that a person can re-read
the page and update the entry.

It uses no API key and no paid service. It asks for one page at a time, says who it is,
obeys robots.txt, and waits between requests to the same site.

Usage:
  python3 scripts/doc_watch.py run [--dry-run] [--report FILE]   read the pages, update data/watch/
  python3 scripts/doc_watch.py issues --report FILE              open or update GitHub issues
  python3 scripts/doc_watch.py self-test [--report FILE]         read every page twice, write nothing

Licensed MIT (see LICENSES/MIT.txt).
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
import pathlib
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import zlib
from dataclasses import asdict, dataclass, field
from html.parser import HTMLParser

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent

AGENT_NAME = "NightCapster-DocWatch"
NORMALIZER_VERSION = 1      # raise this when normalize() changes; pages are then re-recorded quietly
STALE_AFTER_DAYS = 90       # see METHODOLOGY.md, "Re-verification schedule"
THIN_PAGE_CHARS = 400       # less readable text than this means the page cannot be watched
TIMEOUT_SECONDS = 25
ATTEMPTS = 3                # one request, plus up to two retries when the site errors or times out
SAME_HOST_WAIT = 3.0        # seconds between requests to one site
CONFIRM_WAIT = 20.0         # seconds before the second look at a page that seems to have changed
MAX_BYTES = 5_000_000


# ---------------------------------------------------------------------------
# What to watch


@dataclass
class Source:
    url: str
    title: str
    owners: list[str]       # "provider:<id>" or "incident:<id>"


def collect_sources(root: pathlib.Path) -> tuple[list[Source], dict[str, dict]]:
    """Every source URL in the two data files, and the entries that cite them."""
    providers = yaml.safe_load((root / "data" / "providers.yaml").read_text(encoding="utf-8"))
    incidents = yaml.safe_load((root / "incidents" / "incidents.yaml").read_text(encoding="utf-8"))
    by_url: dict[str, Source] = {}
    owners: dict[str, dict] = {}

    def add(owner: str, source: dict) -> None:
        entry = by_url.setdefault(source["url"], Source(source["url"], source["title"], []))
        if owner not in entry.owners:
            entry.owners.append(owner)

    for p in providers["providers"]:
        key = f"provider:{p['id']}"
        owners[key] = {"name": p["name"], "last_verified": str(p["last_verified"]), "file": "data/providers.yaml"}
        for s in p["sources"]:
            add(key, s)
    for inc in incidents["incidents"]:
        key = f"incident:{inc['id']}"
        owners[key] = {"name": f"incident {inc['id']}", "last_verified": str(incidents["last_verified"]),
                       "file": f"incidents/{inc['file']}"}
        for s in inc["sources"]:
            add(key, s)
    return list(by_url.values()), owners


def reverify_due(owners: dict[str, dict], today: dt.date) -> list[dict]:
    due = []
    for key, owner in owners.items():
        age = (today - dt.date.fromisoformat(owner["last_verified"])).days
        if age > STALE_AFTER_DAYS:
            due.append({"owner": key, "name": owner["name"], "file": owner["file"],
                        "last_verified": owner["last_verified"], "age_days": age})
    return due


# ---------------------------------------------------------------------------
# Normalizing a page to readable text
#
# The aim is that a page nobody edited gives the same text every time it is read, and a
# page whose wording changed gives different text. So this drops what changes on every
# load or is not part of the document: scripts, styles, navigation, headers and footers,
# cookie and newsletter boxes, lists of related articles, and dates in short lines such
# as "Last updated 3 March 2026". Dates inside a sentence are kept, because a changed
# date in a sentence can be a changed fact.

_SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "math", "nav", "header", "footer", "aside",
              "form", "iframe", "button", "select", "dialog", "head", "canvas", "video", "audio", "object"}
_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source",
              "track", "wbr"}
_BLOCK_TAGS = {"address", "article", "blockquote", "br", "dd", "details", "div", "dl", "dt", "figcaption",
               "figure", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "li", "main", "ol", "p", "pre", "section",
               "summary", "table", "tbody", "td", "th", "thead", "tr", "ul"}
_SKIP_ROLES = {"navigation", "banner", "contentinfo", "complementary", "search", "dialog", "alert", "alertdialog"}
_BOILERPLATE = re.compile(
    r"(?:^|[-_\s])(?:nav|navbar|navigation|menu|sidebar|breadcrumbs?|footer|cookies?|consent|advert|"
    r"advertisement|ads?|promo|related|recommended|trending|popular|most-read|newsletter|subscribe|social|"
    r"share|sharing|comments?|pagination|feedback|modal|popup)(?:[-_\s]|$)", re.I)

_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
_DATES = re.compile(
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?\b"
    rf"|\b(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+)?\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH},?\s+\d{{4}}\b"
    rf"|\b(?:(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+)?{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b"
    r"|\b\d{1,2}/\d{1,2}/\d{2,4}\b"
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:[ap]\.?m\.?)?(?:\s?(?:UTC|GMT|[A-Z]{2,4}T))?(?=\W|$)", re.I)
_RELATIVE = re.compile(
    r"\b(?:\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
    r"(?:second|minute|min|hour|hr|day|week|month|year)s?\s+ago\b"
    r"|\b\d[\d,.]*[km]?\s+(?:comments?|views?|shares?|likes?|reactions?|replies|reply)\b"
    r"|\b\d+\s+min(?:ute)?s?\s+read\b"
    r"|(?:©|\(c\)|\bcopyright)\s*(?:©\s*)?\d{4}(?:\s*[-–]\s*\d{4})?", re.I)
_SHORT_LINE_WORDS = 12


class _Reader(HTMLParser):
    """Collects the readable text of a page, block by block."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.all: list[str] = []
        self.main: list[str] = []
        self._buffer: list[str] = []
        self._skip: tuple[str, int, bool] | None = None    # (tag, depth, started by a class or id)
        self._main: tuple[str, int] | None = None

    @staticmethod
    def _is_main(tag: str, attrs: dict) -> bool:
        return tag in ("main", "article") or attrs.get("role") == "main"

    @staticmethod
    def _is_boilerplate(attrs: dict) -> bool:
        if "hidden" in attrs or attrs.get("aria-hidden") == "true" or attrs.get("role") in _SKIP_ROLES:
            return True
        return False

    def handle_starttag(self, tag: str, attr_list) -> None:
        attrs = {k: (v or "") for k, v in attr_list}
        if self._skip:
            name, depth, soft = self._skip
            # A wrapper skipped for its class name must not swallow the document itself.
            if soft and self._is_main(tag, attrs):
                self._skip = None
            else:
                if tag == name and tag not in _VOID_TAGS:
                    self._skip = (name, depth + 1, soft)
                return
        if tag in _BLOCK_TAGS:
            self._flush()
        if tag in _VOID_TAGS:
            return
        if tag in _SKIP_TAGS or self._is_boilerplate(attrs):
            self._flush()
            self._skip = (tag, 1, False)
            return
        if not self._is_main(tag, attrs) and _BOILERPLATE.search(f"{attrs.get('class', '')} {attrs.get('id', '')}"):
            self._flush()
            self._skip = (tag, 1, True)
            return
        if self._main:
            if tag == self._main[0]:
                self._main = (tag, self._main[1] + 1)
        elif self._is_main(tag, attrs):
            self._main = (tag, 1)

    def handle_endtag(self, tag: str) -> None:
        if self._skip:
            name, depth, soft = self._skip
            if tag == name:
                self._skip = (name, depth - 1, soft) if depth > 1 else None
            return
        if tag in _BLOCK_TAGS:
            self._flush()
        if self._main and tag == self._main[0]:
            self._flush()
            self._main = (tag, self._main[1] - 1) if self._main[1] > 1 else None

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._buffer.append(data)

    def _flush(self) -> None:
        text = clean_line("".join(self._buffer))
        self._buffer = []
        if text:
            self.all.append(text)
            if self._main:
                self.main.append(text)

    def close(self) -> None:
        super().close()
        self._flush()


def clean_line(text: str) -> str:
    text = " ".join(text.split())
    text = _RELATIVE.sub(" ", text)
    if len(text.split()) <= _SHORT_LINE_WORDS:
        text = _DATES.sub(" ", text)
    text = " ".join(text.split())
    return text if re.search(r"[A-Za-z0-9]", text) else ""


def normalize(html: str) -> list[str]:
    """The readable text of a page, as a list of lines (one per paragraph, heading or cell)."""
    reader = _Reader()
    try:
        reader.feed(html)
        reader.close()
    except Exception:       # a badly broken page: use what was read before the error
        reader._flush()
    lines = reader.main if len(" ".join(reader.main)) >= THIN_PAGE_CHARS else reader.all
    return lines


def line_hash(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8")).hexdigest()[:10]


def page_hash(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def diff_excerpt(old_line_hashes: list[str], new_lines: list[str], limit: int = 8, width: int = 300) -> dict:
    """Which lines are new, and how many old lines are gone.

    Only hashes of the old lines are stored (the repository does not keep copies of other
    people's pages), so the excerpt can show the new wording but not the wording it replaced.
    """
    old = set(old_line_hashes)
    new_hashes = [line_hash(line) for line in new_lines]
    added = [line for line, h in zip(new_lines, new_hashes) if h not in old]
    removed = len(old - set(new_hashes))
    shown = [line if len(line) <= width else line[: width - 1].rstrip() + "…" for line in added[:limit]]
    return {"added": shown, "added_count": len(added), "removed_count": removed}


# ---------------------------------------------------------------------------
# Fetching, politely


@dataclass
class Fetched:
    status: int | None          # HTTP status, or None when there was no answer
    final_url: str = ""
    body: bytes = b""
    content_type: str = ""
    error: str = ""


def decode(fetched: Fetched) -> str:
    m = re.search(r"charset=([\w-]+)", fetched.content_type, re.I)
    charset = m.group(1) if m else None
    if not charset:
        m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", fetched.body[:4096], re.I)
        charset = m.group(1).decode("ascii", "replace") if m else "utf-8"
    try:
        return fetched.body.decode(charset, errors="replace")
    except LookupError:
        return fetched.body.decode("utf-8", errors="replace")


class Fetcher:
    """One GET at a time, with a clear user agent, a timeout, and retries that back off."""

    def __init__(self, repo_url: str, sleep=time.sleep) -> None:
        self.user_agent = f"{AGENT_NAME}/1.0 (+{repo_url}; weekly check that cited pages have not changed)"
        self.sleep = sleep
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _wait_turn(self, host: str, extra: float = 0.0) -> None:
        last = self._last_request.get(host)
        if last is not None:
            remaining = max(SAME_HOST_WAIT, extra) - (time.monotonic() - last)
            if remaining > 0:
                self.sleep(remaining)
        self._last_request[host] = time.monotonic()

    def _get(self, url: str) -> Fetched:
        request = urllib.request.Request(url, headers={
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
            "Accept-Language": "en",
            "Accept-Encoding": "gzip, deflate",
        })
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                body = response.read(MAX_BYTES + 1)[:MAX_BYTES]
                encoding = (response.headers.get("Content-Encoding") or "").lower()
                if encoding == "gzip":
                    body = gzip.decompress(body)
                elif encoding == "deflate":
                    body = zlib.decompress(body)
                return Fetched(response.status, response.geturl(), body, response.headers.get("Content-Type") or "")
        except urllib.error.HTTPError as exc:
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            return Fetched(exc.code, url, b"", "", f"retry-after={retry_after}" if retry_after else "")
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError,
                zlib.error, EOFError) as exc:
            return Fetched(None, url, b"", "", f"{type(exc).__name__}: {getattr(exc, 'reason', exc)}")

    def fetch(self, url: str, extra_wait: float = 0.0) -> Fetched:
        host = urllib.parse.urlsplit(url).netloc
        result = Fetched(None, url, error="not tried")
        for attempt in range(ATTEMPTS):
            self._wait_turn(host, extra_wait)
            result = self._get(url)
            transient = result.status is None or result.status == 429 or result.status >= 500
            if not transient or attempt == ATTEMPTS - 1:
                break
            wait = 5.0 * (3 ** attempt)                     # 5 s, then 15 s
            m = re.match(r"retry-after=(\d+)$", result.error)
            if m:
                wait = min(float(m.group(1)), 120.0)
            self.sleep(wait)
        return result

    def allowed(self, url: str) -> tuple[bool, float]:
        """Whether robots.txt lets this agent read the URL, and any crawl delay it asks for."""
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            fetched = self.fetch(origin + "/robots.txt")
            parser: urllib.robotparser.RobotFileParser | None = urllib.robotparser.RobotFileParser()
            if fetched.status == 200:
                parser.parse(decode(fetched).splitlines())
            elif fetched.status is not None and 400 <= fetched.status < 500:
                parser.parse([])                            # no robots.txt: nothing is disallowed
            else:
                parser = None                               # robots.txt unreachable: do not read the site
            self._robots[origin] = parser
        parser = self._robots[origin]
        if parser is None:
            return False, 0.0
        delay = parser.crawl_delay(AGENT_NAME) or 0.0
        return parser.can_fetch(AGENT_NAME, url), min(float(delay), 30.0)


def save_page_now(fetcher: Fetcher, url: str) -> str | None:
    """Ask the Wayback Machine to keep a copy of the page as it is now. No key is used."""
    request = urllib.request.Request("https://web.archive.org/save/" + url,
                                     headers={"User-Agent": fetcher.user_agent})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            for candidate in (response.geturl(), response.headers.get("Content-Location") or ""):
                m = re.search(r"/web/\d{14}[a-z_]*/.+", candidate)
                if m:
                    return "https://web.archive.org" + m.group(0)
    except Exception:
        return None
    return None


# ---------------------------------------------------------------------------
# The stored records


def record_path(root: pathlib.Path, url: str) -> pathlib.Path:
    parts = urllib.parse.urlsplit(url)
    slug = re.sub(r"[^a-z0-9]+", "-", (parts.netloc + parts.path).lower()).strip("-")[:60].strip("-")
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    return root / "data" / "watch" / "sources" / f"{slug}-{digest}.json"


def load_record(root: pathlib.Path, url: str) -> dict | None:
    path = record_path(root, url)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def write_json(path: pathlib.Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# One look at one source


@dataclass
class Result:
    url: str
    title: str
    owners: list[str]
    status: str                 # readable (so far), then: unchanged, recorded, rerecorded, changed,
                                # or broken, blocked, robots, error, thin, unstable
    http_status: int | None = None
    final_url: str = ""
    detail: str = ""
    excerpt: dict = field(default_factory=dict)
    archive_url: str | None = None
    hash: str = ""


UNREADABLE = {"blocked", "robots", "error", "thin", "unstable"}


def look(fetcher, source: Source) -> tuple[Result, list[str] | None]:
    """Fetch and normalize one page. Returns the result so far and the page's lines, if readable."""
    result = Result(source.url, source.title, source.owners, "error")
    allowed, delay = fetcher.allowed(source.url)
    if not allowed:
        result.status, result.detail = "robots", "robots.txt does not allow this page to be read (or could not be read)"
        return result, None
    fetched = fetcher.fetch(source.url, delay)
    result.http_status, result.final_url = fetched.status, fetched.final_url
    if fetched.status in (404, 410):
        result.status, result.detail = "broken", f"HTTP {fetched.status}"
        return result, None
    if fetched.status in (401, 403, 429, 451):
        result.status, result.detail = "blocked", f"HTTP {fetched.status}: the site refused an automated reader"
        return result, None
    if fetched.status != 200:
        result.status = "error"
        result.detail = f"HTTP {fetched.status}" if fetched.status else (fetched.error or "no answer")
        return result, None
    lines = normalize(decode(fetched))
    if len(" ".join(lines)) < THIN_PAGE_CHARS:
        result.status = "thin"
        result.detail = "too little readable text; the page probably needs JavaScript to show its content"
        return result, None
    result.status, result.hash = "readable", page_hash(lines)
    if fetched.final_url and fetched.final_url.rstrip("/") != source.url.rstrip("/"):
        result.detail = f"redirected to {fetched.final_url}"
    return result, lines


def check_source(fetcher, source: Source, record: dict | None, today: dt.date,
                 archive=save_page_now) -> tuple[Result, dict | None]:
    """Compare one page with its record. Returns the result and the record to store, if it changed."""
    result, lines = look(fetcher, source)
    if lines is None:
        return result, None
    current = record is not None and record.get("normalizer") == NORMALIZER_VERSION
    if current and record["hash"] == result.hash:
        result.status = "unchanged"
        return result, None
    # The page is new to the watch, or looks different. Read it a second time before
    # believing it: a page that differs between two reads a few seconds apart changes
    # on every load, and would raise a false alarm every week.
    fetcher.sleep(CONFIRM_WAIT)
    second, second_lines = look(fetcher, source)
    if second_lines is None or second.hash != result.hash:
        result.status = "unstable"
        result.detail = "two reads a few seconds apart gave different text, so the page cannot be watched reliably"
        return result, None
    new_record = {
        "url": source.url,
        "normalizer": NORMALIZER_VERSION,
        "hash": result.hash,
        "lines": [line_hash(line) for line in lines],
        "first_recorded": (record or {}).get("first_recorded", today.isoformat()),
        "last_changed": (record or {}).get("last_changed"),
    }
    if record is None:
        result.status = "recorded"
    elif not current:
        result.status = "rerecorded"
        result.detail = "recorded again after a change to how pages are normalized; not a change in the page"
    else:
        result.status = "changed"
        result.excerpt = diff_excerpt(record.get("lines", []), lines)
        new_record["last_changed"] = today.isoformat()
        if archive:
            result.archive_url = archive(fetcher, source.url)
    return result, new_record


# ---------------------------------------------------------------------------
# A whole run


def run(root: pathlib.Path, today: dt.date, fetcher, *, dry_run: bool = False, archive=save_page_now) -> dict:
    sources, owners = collect_sources(root)
    results: list[Result] = []
    wrote = False
    for source in sources:
        result, new_record = check_source(fetcher, source, load_record(root, source.url), today,
                                          None if dry_run else archive)
        results.append(result)
        if new_record and not dry_run:
            write_json(record_path(root, source.url), new_record)
            wrote = True
    if not dry_run:
        # Forget records for pages that are no longer cited.
        cited = {record_path(root, s.url).name for s in sources}
        for path in (root / "data" / "watch" / "sources").glob("*.json"):
            if path.name not in cited:
                path.unlink()
                wrote = True
        if wrote:
            log_path = root / "data" / "watch" / "log.json"
            log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {"schema_version": 1}
            log["last_recorded_run"] = today.isoformat()
            events = log.setdefault("events", [])
            for r in results:
                if r.status == "changed":
                    events.append({"date": today.isoformat(), "url": r.url, "title": r.title,
                                   "owners": r.owners, "archive_url": r.archive_url})
            write_json(log_path, log)
    return {
        "date": today.isoformat(),
        "dry_run": dry_run,
        "wrote": wrote,
        "results": [asdict(r) for r in results],
        "reverify_due": reverify_due(owners, today),
        "owners": owners,
    }


def self_test(root: pathlib.Path, fetcher, wait: float = 60.0) -> dict:
    """Read every page twice, a minute apart, and say which ones give the same text both times."""
    sources, _ = collect_sources(root)
    first = [look(fetcher, s)[0] for s in sources]
    fetcher.sleep(wait)
    rows = []
    for source, a in zip(sources, first):
        b = look(fetcher, source)[0] if a.hash else a
        stable = bool(a.hash) and a.hash == b.hash
        rows.append({"url": source.url, "owners": source.owners, "http_status": a.http_status,
                     "status": "stable" if stable else ("unstable" if a.hash else a.status),
                     "detail": a.detail})
    # One request to the Wayback Machine, to confirm that saving a copy works from here.
    stable = next((r["url"] for r in rows if r["status"] == "stable"), None)
    archived = save_page_now(fetcher, stable) if stable else None
    return {"rows": rows, "archive_test": {"url": stable, "archive_url": archived}}


def summary_markdown(report: dict) -> str:
    counts: dict[str, int] = {}
    for r in report["results"]:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    out = [f"## Doc watch, {report['date']}" + (" (dry run)" if report["dry_run"] else ""), "",
           ", ".join(f"{n} {status}" for status, n in sorted(counts.items())) + ".", "",
           "| Status | HTTP | Page | Note |", "|---|---|---|---|"]
    for r in sorted(report["results"], key=lambda r: (r["status"] == "unchanged", r["status"], r["url"])):
        out.append(f"| {r['status']} | {r['http_status'] or ''} | {r['url']} | {r['detail']} |")
    if report["reverify_due"]:
        out += ["", "Re-verification due: " + ", ".join(d["name"] for d in report["reverify_due"]) + "."]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# GitHub issues


class GitHub:
    """The few GitHub REST calls the watch needs. Uses the workflow's own token."""

    def __init__(self, repo: str, token: str, api: str = "https://api.github.com") -> None:
        self.repo, self.token, self.api = repo, token, api.rstrip("/")

    def call(self, method: str, path: str, body: dict | None = None):
        request = urllib.request.Request(
            f"{self.api}/repos/{self.repo}{path}", method=method,
            data=json.dumps(body).encode("utf-8") if body is not None else None,
            headers={"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28", "User-Agent": AGENT_NAME,
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            text = response.read().decode("utf-8")
            return json.loads(text) if text else None

    def ensure_label(self, name: str, color: str, description: str) -> None:
        try:
            self.call("POST", "/labels", {"name": name, "color": color, "description": description})
        except urllib.error.HTTPError as exc:
            if exc.code != 422:         # 422: the label already exists
                raise

    def open_issues(self, label: str) -> list[dict]:
        issues, page = [], 1
        while True:
            batch = self.call("GET", f"/issues?state=open&labels={urllib.parse.quote(label)}&per_page=100&page={page}")
            issues += [i for i in batch if "pull_request" not in i]
            if len(batch) < 100:
                return issues
            page += 1

    def create(self, title: str, body: str, labels: list[str]) -> dict:
        return self.call("POST", "/issues", {"title": title, "body": body, "labels": labels})

    def comment(self, number: int, body: str) -> None:
        self.call("POST", f"/issues/{number}/comments", {"body": body})

    def edit(self, number: int, **fields) -> None:
        self.call("PATCH", f"/issues/{number}", fields)


LABELS = {
    "doc-changed": ("1d4f8f", "The doc watch found that a cited source page changed"),
    "broken-source": ("555a64", "A cited source link no longer works"),
    "reverify-due": ("8a8f99", "An entry was last verified more than 90 days ago"),
    "doc-watch": ("dcd8ce", "Doc watch housekeeping"),
}


def fenced(lines: list[str]) -> str:
    """Quote text from another site so that nothing in it is treated as Markdown."""
    safe = [line.replace("~~~", "~ ~ ~") for line in lines]
    return "~~~~text\n" + "\n".join(safe) + "\n~~~~"


def marker(kind: str, owner: str) -> str:
    return f"<!-- doc-watch:{kind}:{owner} -->"


def find(issues: list[dict], mark: str) -> dict | None:
    return next((i for i in issues if mark in (i.get("body") or "")), None)


def change_text(r: dict, date: str) -> str:
    excerpt = r.get("excerpt") or {}
    parts = [f"**Page:** {r['url']}", f"**Found on:** {date}"]
    if r.get("archive_url"):
        parts.append(f"**Archived copy of the new version:** {r['archive_url']}")
    else:
        parts.append("**Archived copy:** the Wayback Machine did not confirm a new snapshot. "
                     f"Save one by hand: https://web.archive.org/save/{r['url']}")
    parts.append(f"**Earlier copies:** https://web.archive.org/web/*/{r['url']}")
    if excerpt.get("added"):
        more = excerpt["added_count"] - len(excerpt["added"])
        parts.append(f"New or changed lines ({excerpt['added_count']} in all"
                     + (f", first {len(excerpt['added'])} shown" if more > 0 else "") + "):")
        parts.append(fenced(excerpt["added"]))
    if excerpt.get("removed_count"):
        parts.append(f"{excerpt['removed_count']} earlier lines are no longer on the page. Their wording is not "
                     "stored here; compare with the earlier copies linked above.")
    return "\n\n".join(parts)


def sync_issues(gh, report: dict) -> list[str]:
    """Open or update issues for what the run found. Returns a line per action taken."""
    done: list[str] = []
    date, owners = report["date"], report["owners"]
    for name, (color, description) in LABELS.items():
        gh.ensure_label(name, color, description)

    def by_owner(statuses: set[str]) -> dict[str, list[dict]]:
        grouped: dict[str, list[dict]] = {}
        for r in report["results"]:
            if r["status"] in statuses:
                for owner in r["owners"]:
                    grouped.setdefault(owner, []).append(r)
        return grouped

    # A source page changed: one open issue per entry, updated with a comment each time.
    open_changed = gh.open_issues("doc-changed")
    for owner, results in by_owner({"changed"}).items():
        info = owners[owner]
        text = "\n\n---\n\n".join(change_text(r, date) for r in results)
        existing = find(open_changed, marker("doc-changed", owner))
        if existing:
            gh.comment(existing["number"], f"The doc watch found another change on {date}.\n\n{text}")
            done.append(f"commented on #{existing['number']} (doc-changed, {owner})")
        else:
            body = (f"{marker('doc-changed', owner)}\n"
                    f"The weekly doc watch found that a source page cited by **{info['name']}** changed.\n\n"
                    "A change in the page does not mean the entry is wrong. Please re-read the page, compare it "
                    f"with the entry in `{info['file']}`, update the entry and its `last_verified` date if "
                    "needed, and close this issue. The watch never edits the facts itself.\n\n" + text)
            issue = gh.create(f"Source page changed: {info['name']}", body, ["doc-changed"])
            done.append(f"opened #{issue['number']} (doc-changed, {owner})")

    # A source link is broken: one open issue per entry; closed again when the links work.
    open_broken = gh.open_issues("broken-source")
    broken = by_owner({"broken"})
    for owner, results in broken.items():
        info = owners[owner]
        listing = "\n".join(f"- {r['url']} ({r['detail']}, {date})" for r in results)
        existing = find(open_broken, marker("broken-source", owner))
        if existing:
            if not all(r["url"] in existing["body"] for r in results):
                gh.comment(existing["number"], f"Also not found on {date}:\n\n{listing}")
                done.append(f"commented on #{existing['number']} (broken-source, {owner})")
        else:
            body = (f"{marker('broken-source', owner)}\n"
                    f"A source link cited by **{info['name']}** no longer works:\n\n{listing}\n\n"
                    f"Please find where the page moved, or an archived copy, and update `{info['file']}`. "
                    "METHODOLOGY.md says the affected statements are marked unverified until a replacement is found.")
            issue = gh.create(f"Broken source link: {info['name']}", body, ["broken-source"])
            done.append(f"opened #{issue['number']} (broken-source, {owner})")
    readable_owners = {o for r in report["results"] if r["status"] not in UNREADABLE | {"broken"} for o in r["owners"]}
    for issue in open_broken:
        m = re.search(r"<!-- doc-watch:broken-source:(\S+) -->", issue.get("body") or "")
        if m and m.group(1) not in broken and m.group(1) in readable_owners:
            gh.comment(issue["number"], f"On {date} none of this entry's source links returned 'not found'. Closing.")
            gh.edit(issue["number"], state="closed")
            done.append(f"closed #{issue['number']} (broken-source, {m.group(1)})")

    # An entry is older than 90 days: one open issue per entry; closed when it is fresh again.
    open_due = gh.open_issues("reverify-due")
    due = {d["owner"]: d for d in report["reverify_due"]}
    for owner, d in due.items():
        if find(open_due, marker("reverify-due", owner)):
            continue
        body = (f"{marker('reverify-due', owner)}\n"
                f"**{d['name']}** was last verified on {d['last_verified']}, {d['age_days']} days before {date}. "
                f"METHODOLOGY.md asks for a re-check at least every {STALE_AFTER_DAYS} days.\n\n"
                f"Please open each cited page, compare every statement, and update `last_verified` in `{d['file']}` "
                "even if nothing changed. See CONTRIBUTING.md, \"Re-verify a provider\".")
        issue = gh.create(f"Re-verification due: {d['name']}", body, ["reverify-due"])
        done.append(f"opened #{issue['number']} (reverify-due, {owner})")
    for issue in open_due:
        m = re.search(r"<!-- doc-watch:reverify-due:(\S+) -->", issue.get("body") or "")
        if m and m.group(1) not in due:
            gh.comment(issue["number"], f"On {date} this entry's last_verified date is within {STALE_AFTER_DAYS} days. Closing.")
            gh.edit(issue["number"], state="closed")
            done.append(f"closed #{issue['number']} (reverify-due, {m.group(1)})")

    # Pages the watch cannot read: one housekeeping issue, rewritten each run, no comments.
    unreadable = [r for r in report["results"] if r["status"] in UNREADABLE]
    mark = marker("unreadable", "all")
    existing = find(gh.open_issues("doc-watch"), mark)
    if unreadable:
        rows = "\n".join(f"| {r['url']} | {r['status']} | {r['detail']} |" for r in sorted(unreadable, key=lambda r: r["url"]))
        body = (f"{mark}\nOn {date} the doc watch could not read these source pages, so it cannot tell whether they "
                "changed. They need to be re-checked by hand at each re-verification. This issue is rewritten "
                "after every run and closes itself when the list is empty.\n\n"
                f"| Page | Why | Detail |\n|---|---|---|\n{rows}")
        if existing:
            gh.edit(existing["number"], body=body)
            done.append(f"updated #{existing['number']} (unreadable pages: {len(unreadable)})")
        else:
            issue = gh.create("Doc watch: source pages it cannot read", body, ["doc-watch"])
            done.append(f"opened #{issue['number']} (unreadable pages: {len(unreadable)})")
    elif existing:
        gh.edit(existing["number"], state="closed")
        done.append(f"closed #{existing['number']} (all pages readable)")
    return done


# ---------------------------------------------------------------------------


def repo_url(root: pathlib.Path) -> str:
    cfg = yaml.safe_load((root / "site" / "config.yaml").read_text(encoding="utf-8"))
    return str(cfg["repo_url"]).rstrip("/")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["run", "issues", "self-test"])
    ap.add_argument("--root", type=pathlib.Path, default=ROOT)
    ap.add_argument("--report", type=pathlib.Path, help="where to write (run, self-test) or read (issues) the report")
    ap.add_argument("--dry-run", action="store_true", help="read the pages but write nothing")
    ap.add_argument("--today", help="YYYY-MM-DD (default: today, UTC)")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    today = dt.date.fromisoformat(args.today) if args.today else dt.datetime.now(dt.timezone.utc).date()
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")

    if args.command == "issues":
        report = json.loads(args.report.read_text(encoding="utf-8"))
        gh = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"],
                    os.environ.get("GITHUB_API_URL", "https://api.github.com"))
        for line in sync_issues(gh, report) or ["no issues needed"]:
            print(line)
        return 0

    fetcher = Fetcher(repo_url(root))
    if args.command == "self-test":
        report = self_test(root, fetcher)
        text = "## Doc watch self-test\n\nEach page read twice, a minute apart. Nothing was written.\n\n" \
               "| Result | HTTP | Page | Note |\n|---|---|---|---|\n" + "\n".join(
                   f"| {r['status']} | {r['http_status'] or ''} | {r['url']} | {r['detail']} |" for r in report["rows"]) + "\n"
        counts: dict[str, int] = {}
        for r in report["rows"]:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        text += "\n" + ", ".join(f"{n} {status}" for status, n in sorted(counts.items())) + ".\n"
        test = report["archive_test"]
        text += f"\nWayback Machine save test for {test['url']}: {test['archive_url'] or 'no snapshot confirmed'}\n"
    else:
        report = run(root, today, fetcher, dry_run=args.dry_run)
        text = summary_markdown(report)
    print(text)
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as handle:
            handle.write(text)
    if args.report:
        write_json(args.report, report)
    return 0


if __name__ == "__main__":
    sys.exit(main())

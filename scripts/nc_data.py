"""Load and check the data files the site is built from.

Everything shown on the site comes through this module, and every check here stops
the build with a plain message when a data file is missing something the site needs.

Reads local files only. Licensed MIT (see LICENSES/MIT.txt).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import yaml

import build_providers_md as table
import nc_markdown as mdx


class DataError(ValueError):
    """A data file is missing something, or two files disagree."""


# Status words used in data/providers.yaml, beyond those the table generator already maps.
LAG_STATUS = {"documented", "not_documented", "reported", "unverified"}
ALERT_STATUS = {"documented", "not_documented", "unverified"}
EVIDENCE = {"self_reported", "reporting_with_company_statement"}


def parse_date(value, where: str) -> dt.date:
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise DataError(f"{where}: {value!r} is not a date written as YYYY-MM-DD") from None


def _need(mapping, key: str, where: str):
    if not isinstance(mapping, dict) or mapping.get(key) in (None, "", []):
        raise DataError(f"{where}: missing '{key}'")
    return mapping[key]


def _check_url(url: str, where: str) -> None:
    parts = urlsplit(str(url))
    if parts.scheme != "https" or not parts.netloc:
        raise DataError(f"{where}: source URL {url!r} must be a full https:// address")


# ---------------------------------------------------------------------------
# Site settings


@dataclass(frozen=True)
class Config:
    base_url: str
    repo_url: str
    default_branch: str
    site_name: str
    copyright_year: int
    copyright_holder: str
    stale_after_days: int

    @property
    def host(self) -> str:
        return urlsplit(self.base_url).netloc

    @property
    def custom_domain(self) -> str | None:
        """The host to write into CNAME, or None while the site is on github.io."""
        return None if self.host.endswith(".github.io") else self.host


def load_config(root: pathlib.Path) -> Config:
    path = root / "site" / "config.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    where = "site/config.yaml"
    base_url = str(_need(raw, "base_url", where))
    parts = urlsplit(base_url)
    if parts.scheme != "https" or not parts.netloc or not base_url.endswith("/"):
        raise DataError(f"{where}: base_url must be an https:// address ending with '/'")
    repo_url = str(_need(raw, "repo_url", where)).rstrip("/")
    cfg = Config(
        base_url=base_url,
        repo_url=repo_url,
        default_branch=str(raw.get("default_branch", "main")),
        site_name=str(_need(raw, "site_name", where)),
        copyright_year=int(_need(raw, "copyright_year", where)),
        copyright_holder=str(_need(raw, "copyright_holder", where)),
        stale_after_days=int(raw.get("stale_after_days", 90)),
    )
    cname = root / "CNAME"
    if cname.exists() and cname.read_text(encoding="utf-8").strip() != (cfg.custom_domain or ""):
        raise DataError("CNAME does not match the host in site/config.yaml base_url; change base_url, not CNAME")
    return cfg


# ---------------------------------------------------------------------------
# Sources and dates


def source_accessed(source: dict, entry_last_verified, where: str) -> dt.date:
    """The date a source link was read.

    A source may carry its own 'accessed' date. Where it does not, the entry's
    last_verified date applies: METHODOLOGY.md defines last_verified as the day each
    statement was compared with the cited page. A source with neither is an error.
    """
    if source.get("accessed"):
        return parse_date(source["accessed"], f"{where} source {source.get('url')!r} accessed")
    if entry_last_verified:
        return parse_date(entry_last_verified, f"{where} last_verified")
    raise DataError(f"{where}: source {source.get('url')!r} has no access date (no 'accessed' and no 'last_verified')")


def check_sources(sources, entry_last_verified, where: str) -> None:
    if not isinstance(sources, list) or not sources:
        raise DataError(f"{where}: needs at least one source")
    for source in sources:
        _need(source, "title", f"{where} source")
        _check_url(_need(source, "url", f"{where} source"), where)
        source_accessed(source, entry_last_verified, where)


# ---------------------------------------------------------------------------
# Providers


def load_providers(root: pathlib.Path) -> dict:
    where = "data/providers.yaml"
    data = yaml.safe_load((root / "data" / "providers.yaml").read_text(encoding="utf-8"))
    for key in ("dataset_version", "dataset_date", "verified_on", "providers"):
        _need(data, key, where)
    parse_date(data["dataset_date"], f"{where} dataset_date")
    parse_date(data["verified_on"], f"{where} verified_on")
    seen: set[str] = set()
    for p in data["providers"]:
        pid = _need(p, "id", where)
        w = f"{where} provider '{pid}'"
        if pid in seen or not re.fullmatch(r"[a-z0-9_]+", str(pid)):
            raise DataError(f"{w}: id must be unique and use only a-z, 0-9 and _")
        seen.add(pid)
        _need(p, "name", w)
        parse_date(_need(p, "last_verified", w), f"{w} last_verified")
        cap = _need(p, "hard_cap", w)
        _one_of(cap.get("exists"), table.CAP, f"{w} hard_cap.exists")
        _need(cap, "behavior", f"{w} hard_cap")
        if not isinstance(cap.get("scopes", []), list):
            raise DataError(f"{w} hard_cap.scopes: must be a list")
        alerts = p.get("alert_only_budgets")
        if isinstance(alerts, dict):
            _one_of(alerts.get("status"), ALERT_STATUS, f"{w} alert_only_budgets.status")
            _need(alerts, "detail", f"{w} alert_only_budgets")
        elif not alerts:
            raise DataError(f"{w}: missing 'alert_only_budgets'")
        _one_of(_need(p, "auto_reload", w).get("status"), table.RELOAD, f"{w} auto_reload.status")
        _need(p["auto_reload"], "detail", f"{w} auto_reload")
        _one_of(_need(p, "automatic_limit_increases", w).get("status"), table.AUTO, f"{w} automatic_limit_increases.status")
        _need(p["automatic_limit_increases"], "detail", f"{w} automatic_limit_increases")
        _one_of(_need(p, "enforcement_lag", w).get("status"), LAG_STATUS, f"{w} enforcement_lag.status")
        _need(p["enforcement_lag"], "detail", f"{w} enforcement_lag")
        _need(p, "verify_by_hand", w)
        _one_of(_need(p, "admin_api_read", w).get("available"), table.API, f"{w} admin_api_read.available")
        check_sources(p.get("sources"), p["last_verified"], w)
    return data


def _one_of(value, allowed, where: str) -> None:
    if value not in allowed:
        raise DataError(f"{where}: {value!r} is not one of {sorted(allowed)}")


def providers_md_is_current(root: pathlib.Path) -> bool:
    """True when data/providers.md matches what the generator would write now."""
    import contextlib
    import io
    import sys

    old_argv, old_src, old_out = sys.argv, table.SRC, table.OUT
    table.SRC = root / "data" / "providers.yaml"
    table.OUT = root / "data" / "providers.md"
    sys.argv = ["build_providers_md.py", "--check"]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            table.main()
        return True
    except SystemExit as exc:
        return exc.code in (0, None)
    finally:
        sys.argv, table.SRC, table.OUT = old_argv, old_src, old_out


# ---------------------------------------------------------------------------
# Incidents


@dataclass
class IncidentPage:
    title: str                       # the '# ' heading of the incident file
    meta: dict[str, str]             # the '- **Key:** value' lines under the heading
    sections: list[mdx.Section]      # every '## ' section except Sources
    extra_sources: list[dict]        # links listed under Sources that are not in incidents.yaml
    closing: str                     # the note after the source list


_META = re.compile(r"^- \*\*(.+?):\*\*\s*(.*)$")
_LINK_ITEM = re.compile(r"^- \[(.+?)\]\((\S+?)\)\s*$")


def parse_incident_file(text: str, where: str) -> tuple[str, dict[str, str], list[mdx.Section]]:
    title, body = mdx.title_and_body(text, where)
    preamble, sections = mdx.split_sections(body)
    meta: dict[str, str] = {}
    for line in preamble.splitlines():
        m = _META.match(line.strip())
        if m:
            meta[m.group(1).strip()] = m.group(2).strip()
        elif line.strip():
            raise DataError(f"{where}: unexpected line before the first section: {line.strip()!r}")
    return title, meta, sections


def load_incidents(root: pathlib.Path) -> dict:
    where = "incidents/incidents.yaml"
    data = yaml.safe_load((root / "incidents" / "incidents.yaml").read_text(encoding="utf-8"))
    file_verified = parse_date(_need(data, "last_verified", where), f"{where} last_verified")
    seen: set[str] = set()
    for inc in _need(data, "incidents", where):
        iid = str(_need(inc, "id", where))
        w = f"{where} incident '{iid}'"
        if iid in seen or not re.fullmatch(r"[a-z0-9-]+", iid):
            raise DataError(f"{w}: id must be unique and use only a-z, 0-9 and -")
        seen.add(iid)
        for key in ("file", "date_of_incident", "date_reported", "provider", "amount",
                    "victim_type", "cause", "outcome", "evidence"):
            _need(inc, key, w)
        parse_date(inc["date_reported"], f"{w} date_reported")
        if not isinstance(inc.get("amount_usd"), (int, float)):
            raise DataError(f"{w}: amount_usd must be a number")
        _one_of(inc["evidence"], EVIDENCE, f"{w} evidence")
        check_sources(inc.get("sources"), None, w)

        path = root / "incidents" / str(inc["file"])
        if not path.is_file():
            raise DataError(f"{w}: file incidents/{inc['file']} does not exist")
        fw = f"incidents/{inc['file']}"
        title, meta, sections = parse_incident_file(path.read_text(encoding="utf-8"), fw)
        # The incident file repeats a few facts from the index. They must agree.
        if meta.get("ID") != iid:
            raise DataError(f"{fw}: ID line says {meta.get('ID')!r} but incidents.yaml says {iid!r}")
        if not meta.get("Reported", "").startswith(str(inc["date_reported"])):
            raise DataError(f"{fw}: Reported line {meta.get('Reported')!r} does not start with "
                            f"date_reported {inc['date_reported']!r} from incidents.yaml")
        page_verified = parse_date(_need(meta, "Last verified", fw), f"{fw} Last verified")
        if page_verified != file_verified:
            raise DataError(f"{fw}: Last verified {page_verified} differs from incidents.yaml last_verified {file_verified}")

        known = {s["url"] for s in inc["sources"]}
        extra: list[dict] = []
        closing = ""
        kept: list[mdx.Section] = []
        for s in sections:
            if mdx.plain_text(s.title).strip().lower() != "sources":
                kept.append(s)
                continue
            rest: list[str] = []
            for line in s.body.splitlines():
                m = _LINK_ITEM.match(line.strip())
                if m:
                    _check_url(m.group(2), fw)
                    if m.group(2) not in known:
                        extra.append({"title": mdx.plain_text(m.group(1)), "url": m.group(2),
                                      "accessed": page_verified.isoformat()})
                elif line.strip():
                    rest.append(line)
            closing = "\n".join(rest)
        inc["_page"] = IncidentPage(title, meta, kept, extra, closing)
    return data


# ---------------------------------------------------------------------------
# Changelog


@dataclass
class Release:
    version: str
    date: dt.date
    body: str


_RELEASE = re.compile(r"^\[(?P<version>[^\]]+)\]\s*-\s*(?P<date>\d{4}-\d{2}-\d{2})$")


def load_changelog(root: pathlib.Path) -> tuple[str, list[Release]]:
    text = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    _, body = mdx.title_and_body(text, "CHANGELOG.md")
    intro, sections = mdx.split_sections(body)
    releases = []
    for s in sections:
        m = _RELEASE.match(s.title.strip())
        if not m:
            raise DataError(f"CHANGELOG.md: release heading {s.title!r} must look like '[0.1.0] - 2026-12-12'")
        releases.append(Release(m["version"], parse_date(m["date"], "CHANGELOG.md"), s.body))
    if not releases:
        raise DataError("CHANGELOG.md: no releases found")
    return intro, releases


# ---------------------------------------------------------------------------
# Doc watch records (written by scripts/doc_watch.py, read here)


@dataclass
class Watch:
    last_recorded_run: dt.date | None
    sources: dict[str, dict]     # url -> record
    events: list[dict]           # documentation changes, newest first


def load_watch(root: pathlib.Path) -> Watch:
    base = root / "data" / "watch"
    log_path = base / "log.json"
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {}
    last = log.get("last_recorded_run")
    sources: dict[str, dict] = {}
    for path in sorted((base / "sources").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        where = f"data/watch/sources/{path.name}"
        _need(record, "url", where)
        _need(record, "hash", where)
        record["first_recorded"] = parse_date(_need(record, "first_recorded", where), where)
        record["last_changed"] = parse_date(record["last_changed"], where) if record.get("last_changed") else None
        sources[record["url"]] = record
    events = []
    for event in log.get("events", []):
        where = "data/watch/log.json event"
        event = dict(event)
        event["date"] = parse_date(_need(event, "date", where), where)
        _need(event, "url", where)
        _need(event, "owners", where)
        events.append(event)
    events.sort(key=lambda e: (e["date"], e["url"]), reverse=True)
    return Watch(parse_date(last, "data/watch/log.json last_recorded_run") if last else None, sources, events)


def watch_summary(urls: list[str], watch: Watch) -> dict:
    """What the doc watch knows about one entry's source pages."""
    records = [watch.sources[u] for u in urls if u in watch.sources]
    changed = [r["last_changed"] for r in records if r["last_changed"]]
    return {
        "total": len(urls),
        "watched": len(records),
        "since": min((r["first_recorded"] for r in records), default=None),
        "last_changed": max(changed, default=None),
    }


# ---------------------------------------------------------------------------
# Cross-file agreement


def check_agreement(root: pathlib.Path, providers: dict, incidents: dict, releases: list[Release]) -> None:
    """Facts that appear in more than one file must say the same thing."""
    version, date = str(providers["dataset_version"]), parse_date(providers["dataset_date"], "dataset_date")
    newest = releases[0]
    if newest.version != version or newest.date != date:
        raise DataError(
            f"CHANGELOG.md newest release is {newest.version} ({newest.date}) but data/providers.yaml "
            f"says dataset_version {version} ({date})")
    checklist = (root / "CHECKLIST.md").read_text(encoding="utf-8")
    m = re.search(r"^Version (\S+) \((\d{4}-\d{2}-\d{2})\)\. Provider facts last verified (\d{4}-\d{2}-\d{2})\.",
                  checklist, re.M)
    if not m:
        raise DataError("CHECKLIST.md: expected a line 'Version X (YYYY-MM-DD). Provider facts last verified YYYY-MM-DD.'")
    if (m[1], m[2], m[3]) != (version, date.isoformat(), str(providers["verified_on"])):
        raise DataError(
            f"CHECKLIST.md says version {m[1]} ({m[2]}), facts verified {m[3]}; data/providers.yaml says "
            f"{version} ({date}), verified {providers['verified_on']}")
    index = (root / "incidents" / "README.md").read_text(encoding="utf-8")
    for inc in incidents["incidents"]:
        if f"[{inc['id']}]({inc['file']})" not in index:
            raise DataError(f"incidents/README.md does not list incident {inc['id']}")
    if not providers_md_is_current(root):
        raise DataError("data/providers.md is out of date; run: python3 scripts/build_providers_md.py")

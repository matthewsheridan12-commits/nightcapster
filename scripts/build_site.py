#!/usr/bin/env python3
"""Build the NightCapster site from the repository's data files.

Every page is generated from data/providers.yaml, incidents/incidents.yaml, the incident
files, the Markdown documents and data/watch/. The Wake-Up Call page also uses the model in
scripts/nc_wakeup.py, whose figures are read out of data/providers.yaml when the site is built. Nothing on the site is typed twice: change
a data file, run this script, and the site changes with it.

Reads local files only. Takes no API keys and makes no network calls.
Licensed MIT (see LICENSES/MIT.txt).

Usage:  python3 scripts/build_site.py                  (writes _site/)
        python3 scripts/build_site.py --out DIR        (writes DIR/)
        python3 scripts/build_site.py --check          (check the data files, write nothing)
        python3 scripts/build_site.py --today 2027-03-01   (build as if on that date)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import sys
from urllib.parse import urlsplit

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build_open_data as open_data  # noqa: E402
import build_providers_md as table  # noqa: E402
import nc_data as data  # noqa: E402
import nc_markdown as mdx  # noqa: E402
import nc_selfcheck as selfcheck  # noqa: E402
import nc_wakeup as wakeup  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

NAV = [
    ("checklist/", "Checklist"),
    ("wake-up-call/", "Wake-Up Call"),
    ("providers/", "Provider facts"),
    ("incidents/", "Incidents"),
    ("changes/", "What changed"),
    ("method/", "Method"),
    ("corrections/", "Corrections"),
]

# Plain-English meaning of each status word, shown next to the word itself on the provider
# page. The words are the ones in data/providers.yaml; the labels are the ones the table
# generator (scripts/build_providers_md.py) already uses for data/providers.md.
VOCABULARY = [
    ("Hard cap in the provider account", "hard_cap.exists", table.CAP),
    ("Auto-reload or top-up", "auto_reload.status", table.RELOAD),
    ("Automatic limit or tier increases", "automatic_limit_increases.status", table.AUTO),
    ("Admin API can read the setting", "admin_api_read.available", table.API),
]

EVIDENCE_LABEL = {
    "self_reported": "Self-reported",
    "reporting_with_company_statement": "Reporting with a company statement",
}


def format_usd(value: float) -> str:
    """12000 -> 'US$12,000'; 82314.44 -> 'US$82,314.44'."""
    if float(value) == int(value):
        return f"US${int(value):,}"
    return f"US${value:,.2f}"


# "about", then a US-dollar figure: "about US$12,000" or "about $3,000". A figure in another
# currency ("about A$10", "about AUD 17,000") is not matched.
_ABOUT_USD = re.compile(r"\babout\s+(?:US)?\$(\d[\d,]*(?:\.\d+)?)")


def usd_is_approximate(amount: str, amount_usd: float) -> bool:
    """True when an incident's own 'amount' text says "about" right before its amount_usd figure.

    That is how the data marks a US-dollar figure converted from another currency. The large
    figure on an incident card then says "about" too. Nothing is typed twice: the word is read
    from the text every time the site is built.
    """
    cents = round(float(amount_usd) * 100)
    return any(round(float(m.group(1).replace(",", "")) * 100) == cents
               for m in _ABOUT_USD.finditer(str(amount)))


def long_date(value: dt.date) -> str:
    return f"{value.day} {value.strftime('%B %Y')}"


def humanize(token: str) -> str:
    return str(token).replace("_", " ")


def first_word(text: str) -> str:
    return re.split(r"[\s/(]", text.strip(), maxsplit=1)[0].lower()


# ---------------------------------------------------------------------------


class Site:
    def __init__(self, root: pathlib.Path, out: pathlib.Path, today: dt.date, watch_run: dt.date | None):
        self.root, self.out, self.today = root, out, today
        self.cfg = data.load_config(root)
        self.providers = data.load_providers(root)
        self.incidents = data.load_incidents(root)
        self.changelog_intro, self.releases = data.load_changelog(root)
        self.watch = data.load_watch(root)
        data.check_agreement(root, self.providers, self.incidents, self.releases)

        runs = [d for d in (self.watch.last_recorded_run, watch_run) if d]
        self.watch_last_run = max(runs, default=None)

        pages = {
            "README.md": "",
            "CHECKLIST.md": "checklist/",
            "METHODOLOGY.md": "method/",
            "CORRECTIONS.md": "corrections/",
            "SECURITY.md": "security/",
            "CHANGELOG.md": "changes/",
            "data/providers.md": "providers/",
            "site/templates/wake-up-call.html": "wake-up-call/",
            "site/templates/self-check.html": selfcheck.PATH,
            "incidents/": "incidents/",
            "incidents/README.md": "incidents/",
        }
        for inc in self.incidents["incidents"]:
            pages[f"incidents/{inc['file']}"] = f"incidents/{inc['id']}/"
        dirs = {p.relative_to(root).as_posix() for p in root.iterdir() if p.is_dir()}
        self.links = mdx.LinkMap(pages, self.cfg.repo_url, self.cfg.default_branch, dirs)

        self.env = Environment(
            loader=FileSystemLoader(root / "site" / "templates"),
            autoescape=select_autoescape(["html", "xml"]),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.env.filters.update(usd=format_usd, long_date=long_date, humanize=humanize, md=mdx.render_inline)
        self.written: list[str] = []

    # -- helpers ------------------------------------------------------------

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def md(self, text: str, source: str, page: str, **kw) -> mdx.Rendered:
        return mdx.render(text, links=self.links, source_path=source, page_path=page, **kw)

    def age_days(self, date) -> int:
        return (self.today - data.parse_date(date, "date")).days

    def is_stale(self, date) -> bool:
        return self.age_days(date) > self.cfg.stale_after_days

    def write(self, path: str, text: str) -> None:
        target = self.out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        self.written.append(path)

    def page(self, template: str, page_path: str, *, title: str, description: str, **ctx) -> None:
        cfg = self.cfg

        def url(path: str = "") -> str:
            return mdx.relative_url(page_path, path)

        html = self.env.get_template(template).render(
            cfg=cfg, nav=NAV, url=url, page_path=page_path,
            canonical=cfg.base_url + page_path,
            title=title, description=" ".join(description.split()),
            today=self.today, dataset=self.dataset(), watch_last_run=self.watch_last_run,
            stale_after_days=cfg.stale_after_days, **ctx)
        self.write(page_path + "index.html", html)

    def dataset(self) -> dict:
        p = self.providers
        return {
            "version": p["dataset_version"],
            "date": data.parse_date(p["dataset_date"], "dataset_date"),
            "verified_on": data.parse_date(p["verified_on"], "verified_on"),
        }

    # -- view models --------------------------------------------------------

    def provider_views(self, checklist_sections: dict[str, str]) -> list[dict]:
        views = []
        for p in self.providers["providers"]:
            alerts = p["alert_only_budgets"]
            sources = [{
                "title": s["title"], "url": s["url"],
                "accessed": data.source_accessed(s, p["last_verified"], p["id"]),
            } for s in p["sources"]]
            views.append({
                "id": p["id"],
                "anchor": p["id"].replace("_", "-"),
                "name": p["name"],
                "short_name": p["name"].split(" (")[0],
                "last_verified": data.parse_date(p["last_verified"], p["id"]),
                "age_days": self.age_days(p["last_verified"]),
                "stale": self.is_stale(p["last_verified"]),
                "cap": p["hard_cap"],
                "cap_label": table.CAP[p["hard_cap"]["exists"]],
                "alerts_status": alerts.get("status") if isinstance(alerts, dict) else None,
                "alerts_detail": alerts["detail"] if isinstance(alerts, dict) else alerts,
                "reload": p["auto_reload"],
                "reload_label": table.RELOAD[p["auto_reload"]["status"]],
                "increases": p["automatic_limit_increases"],
                "increases_label": table.AUTO[p["automatic_limit_increases"]["status"]],
                "lag": p["enforcement_lag"],
                "key_notes": p.get("key_scope_notes"),
                "verify_by_hand": p["verify_by_hand"],
                "api": p["admin_api_read"],
                "api_label": table.API[p["admin_api_read"]["available"]],
                "not_verified": p.get("not_verified") or [],
                "sources": sources,
                "watch": data.watch_summary([s["url"] for s in p["sources"]], self.watch),
                "checklist_anchor": checklist_sections.get(first_word(p["name"])),
            })
        return views

    def incident_views(self) -> list[dict]:
        views = []
        for inc in self.incidents["incidents"]:
            page: data.IncidentPage = inc["_page"]
            sources = [{"title": s["title"], "url": s["url"],
                        "accessed": data.source_accessed(s, None, inc["id"])} for s in inc["sources"]]
            extra = [{"title": s["title"], "url": s["url"],
                      "accessed": data.parse_date(s["accessed"], inc["id"])} for s in page.extra_sources]
            views.append({
                "id": inc["id"],
                "path": f"incidents/{inc['id']}/",
                "file": inc["file"],
                "title": mdx.plain_text(page.title),
                "provider": inc["provider"],
                "amount": inc["amount"],
                "amount_usd": inc["amount_usd"],
                "amount_usd_about": usd_is_approximate(inc["amount"], inc["amount_usd"]),
                "amount_note": inc.get("amount_note"),
                "usual": inc.get("usual_monthly_spend"),
                "who": inc["victim_type"],
                "date_of_incident": inc["date_of_incident"],
                "date_reported": data.parse_date(inc["date_reported"], inc["id"]),
                "cause": inc["cause"],
                "outcome": inc["outcome"],
                "evidence": inc["evidence"],
                "evidence_label": EVIDENCE_LABEL[inc["evidence"]],
                "evidence_detail": page.meta.get("Evidence type"),
                "last_verified": data.parse_date(page.meta["Last verified"], inc["id"]),
                "sources": sources,
                "extra_sources": extra,
                "watch": data.watch_summary([s["url"] for s in inc["sources"]], self.watch),
                "_page": page,
            })
        return views

    # -- pages --------------------------------------------------------------

    def build(self) -> None:
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        shutil.copytree(self.root / "site" / "static", self.out / "assets")

        checklist = self.build_checklist()
        providers = self.provider_views(checklist["provider_sections"])
        incidents = self.incident_views()
        self.build_home(providers, incidents, checklist)
        self.build_providers(providers)
        self.build_incidents(incidents)
        self.build_wake_up_call(providers, incidents)
        self.build_self_check(providers)
        changes = self.build_changes(providers, incidents)
        self.build_documents()
        self.build_extras(changes)
        open_data.write_outputs(self, incidents)

    def build_checklist(self) -> dict:
        source = "CHECKLIST.md"
        title, body = mdx.title_and_body(self.read(source), source)
        state = mdx.ChecklistState()
        rendered = self.md(body, source, "checklist/", checklist=state)
        if not state.items:
            raise data.DataError("CHECKLIST.md: no '- [ ]' items found")
        _, sections = mdx.split_sections(body)
        every = mdx.find_section(sections, "Do this for every provider you use", source)
        words = mdx.find_section(sections, "Words used here", source)
        provider_block = mdx.find_section(sections, "Provider sections", source)
        _, provider_sections = mdx.split_sections(provider_block.body, level=3)
        # Section ids, as the renderer made them, for the provider sub-headings.
        ids = {text: slug for level, slug, text in rendered.headings if level == 3}
        by_word: dict[str, str] = {}
        for s in provider_sections:
            text = mdx.plain_text(s.title)
            word = first_word(text)
            if word in by_word:
                raise data.DataError(f"CHECKLIST.md: two provider sections start with {word!r}")
            by_word[word] = ids[text]
        first_steps = [item.text for item in state.items if item.section_id == mdx.slugify(mdx.plain_text(every.title))]
        self.page(
            "checklist.html", "checklist/",
            title=mdx.plain_text(title),
            description="A step-by-step list for checking each AI provider's spending settings by hand. "
                        "No keys, no scripts. Ticks are saved only in your own browser.",
            heading=mdx.plain_text(title), body=rendered.html,
            total=len(state.items), sections=[(slug, text) for level, slug, text in rendered.headings if level == 2],
            provider_sections=[(ids[mdx.plain_text(s.title)], mdx.plain_text(s.title)) for s in provider_sections],
        )
        return {
            "total": len(state.items),
            "first_steps": first_steps,
            "universal_count": len(first_steps),
            "provider_sections": by_word,
            "provider_section_count": len(provider_sections),
            "words": words,
        }

    def build_home(self, providers: list[dict], incidents: list[dict], checklist: dict) -> None:
        source = "README.md"
        _, body = mdx.title_and_body(self.read(source), source)
        preamble, sections = mdx.split_sections(body)
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", preamble) if p.strip()]
        if not paragraphs or not re.fullmatch(r"\*\*.+\*\*", paragraphs[0], re.S):
            raise data.DataError("README.md: the first paragraph must be the one-sentence promise in **bold**")
        promise = mdx.plain_text(paragraphs[0])
        facts = mdx.find_section(sections, "How we handle facts", source)
        about = mdx.find_section(sections, "Not affiliated, not advice", source)
        website = mdx.find_section(sections, "The website and the weekly doc watch", source)
        _, website_parts = mdx.split_sections(website.body, level=3)
        security = mdx.find_section(website_parts, "Security", source)
        biggest = sorted(incidents, key=lambda i: i["amount_usd"], reverse=True)[:3]
        # Two definitions from the checklist's own glossary explain the problem in its words.
        glossary = []
        for line in checklist["words"].body.splitlines():
            m = re.match(r"^- \*\*(.+?):\*\*\s*(.+)$", line.strip())
            if m:
                glossary.append((mdx.plain_text(m[1]), mdx.render_inline(m[2])))
        self.page(
            "home.html", "",
            title=f"{self.cfg.site_name}: stop surprise AI API bills",
            description=promise,
            promise=promise,
            intro=self.md("\n\n".join(paragraphs[1:2]), source, "").html,
            biggest=biggest, incident_count=len(incidents),
            providers=providers, checklist=checklist,
            glossary=[g for g in glossary if g[0].lower().startswith(("hard cap", "alert"))],
            facts=self.md(facts.body, source, "").html,
            about=self.md(about.body, source, "").html,
            security=self.md(security.body, source, "").html,
            self_check={"title": selfcheck.TITLE, "path": selfcheck.PATH},
        )

    def build_providers(self, providers: list[dict]) -> None:
        method = self.read("METHODOLOGY.md")
        _, body = mdx.title_and_body(method, "METHODOLOGY.md")
        _, sections = mdx.split_sections(body)
        words = mdx.find_section(sections, "Words we use for gaps", "METHODOLOGY.md")
        used = {
            "hard_cap.exists": {p["cap"]["exists"] for p in providers},
            "auto_reload.status": {p["reload"]["status"] for p in providers},
            "automatic_limit_increases.status": {p["increases"]["status"] for p in providers},
            "admin_api_read.available": {p["api"]["available"] for p in providers},
        }
        vocabulary = [
            (label, [(word, text) for word, text in mapping.items() if word in used[field]])
            for label, field, mapping in VOCABULARY
        ]
        cap_options = [(word, table.CAP[word]) for word in table.CAP if word in used["hard_cap.exists"]]
        self.page(
            "providers.html", "providers/",
            title="What the provider's docs say",
            description=f"What {len(providers)} AI providers' own documentation says about spending caps, "
                        "alert-only budgets and auto-reload, with source links and the date each was last verified.",
            providers=providers, vocabulary=vocabulary, cap_options=cap_options,
            words=self.md(words.body, "METHODOLOGY.md", "providers/").html,
            any_stale=any(p["stale"] for p in providers),
        )

    def build_incidents(self, incidents: list[dict]) -> None:
        index_source = "incidents/README.md"
        _, body = mdx.title_and_body(self.read(index_source), index_source)
        intro = re.split(r"\n\s*\n", body.strip())[0]
        self.page(
            "incidents.html", "incidents/",
            title="Incident library",
            description=f"{len(incidents)} reported cases of runaway AI API bills, each with the amount, dates, "
                        "cause, outcome and a link to the reporting it comes from.",
            incidents=sorted(incidents, key=lambda i: i["date_reported"], reverse=True),
            intro=self.md(intro, index_source, "incidents/").html,
            verified=data.parse_date(self.incidents["last_verified"], "incidents.yaml"),
        )
        for inc in incidents:
            page: data.IncidentPage = inc["_page"]
            source = f"incidents/{inc['file']}"
            used: set[str] = {"facts", "sources"}
            sections = [
                (rendered.headings[0][1], mdx.plain_text(s.title), rendered.html)
                for s in page.sections
                for rendered in [self.md(f"## {s.title}\n\n{s.body}", source, inc["path"], used_ids=used)]
            ]
            self.page(
                "incident.html", inc["path"],
                title=inc["title"],
                description=f"Reported {inc['date_reported'].isoformat()}: {inc['amount']}. {inc['provider']}. "
                            "A summary of third-party reporting, with sources.",
                inc=inc, sections=sections,
                closing=self.md(page.closing, source, inc["path"]).html if page.closing else "",
            )

    def build_wake_up_call(self, providers: list[dict], incidents: list[dict]) -> None:
        """The Wake-Up Call page, and the calculator's inputs as files anyone can download.

        The page does its arithmetic in the browser from assets/js/wake-up-call-data.js, which
        holds exactly what data/wake-up-call.json holds. The page never requests the JSON.
        """
        export = wakeup.build_export(self.providers, self.incidents)
        examples = wakeup.build_examples(export)
        self.write("data/wake-up-call.json", json.dumps(export, ensure_ascii=False, indent=1) + "\n")
        self.write("data/wake-up-call-examples.json", json.dumps(examples, ensure_ascii=False, indent=1) + "\n")
        self.write("assets/js/wake-up-call-data.js",
                   "// Built by scripts/build_site.py from data/providers.yaml and incidents/incidents.yaml.\n"
                   "// The same content as data/wake-up-call.json. Do not edit by hand.\n"
                   "window.NIGHTCAPSTER_WAKE_UP_CALL = "
                   + json.dumps(export, ensure_ascii=True, separators=(",", ":")) + ";\n")
        paths = {i["id"]: i for i in incidents}
        starts = [{
            "id": i["id"], "amount": i["amount"], "provider": i["provider"], "rate_text": i["rate_text"],
            "rate": wakeup.format_rate(i["rate_text"]),
            "window": wakeup.format_quantity(i["window"]["hours"], "hours"), "phrase": i["window"]["phrase"],
            "path": paths[i["id"]]["path"], "title": paths[i["id"]]["title"], "sources": paths[i["id"]]["sources"],
        } for i in export["incidents"] if i["rate_text"]]
        windows = [wakeup.format_quantity(h, "hours") for h in export["windows_hours"]]
        window_text = ", ".join(windows[:-1]) + " and " + windows[-1]
        anchors = {p["id"]: p["anchor"] for p in providers}
        self.page(
            "wake-up-call.html", "wake-up-call/",
            title="Wake-Up Call",
            description=f"See the bill you could wake up to: the most an AI provider could charge after {window_text} "
                        "at a runaway spend rate, before its documented controls stop spend. A model, not a prediction.",
            notice=wakeup.NOTICE, window_text=window_text,
            compare_hours=export["compare_at_hours"],
            choices=[(p["id"], p["short_name"]) for p in export["providers"]],
            rows=[{**row, "anchor": anchors[row["id"]]} for row in wakeup.table_rows(export)],
            labels={"cap": table.CAP, "reload": table.RELOAD, "increase": table.AUTO},
            starts=starts,
        )

    def build_self_check(self, providers: list[dict]) -> None:
        """The $51 Self-Check page.

        Every verdict is worked out here, at build time, by scripts/nc_selfcheck.py, for every
        provider and every answer. The page's script, assets/js/self-check-data.js, only looks
        them up and shows them. No JSON download is published for this page.
        """
        export = selfcheck.build_export(self.providers)
        self.write("assets/js/self-check-data.js",
                   "// Built by scripts/build_site.py from data/providers.yaml, using scripts/nc_selfcheck.py.\n"
                   "// Every verdict is worked out at build time. Do not edit by hand.\n"
                   "window.NIGHTCAPSTER_SELF_CHECK = "
                   + json.dumps(export, ensure_ascii=True, separators=(",", ":")) + ";\n")
        method = self.read("METHODOLOGY.md")
        _, body = mdx.title_and_body(method, "METHODOLOGY.md")
        _, sections = mdx.split_sections(body)
        mdx.find_section(sections, selfcheck.METHOD_SECTION, "METHODOLOGY.md")
        rows = [{
            "name": p["name"], "anchor": p["anchor"], "last_verified": p["last_verified"],
            "cap": p["cap"]["exists"], "cap_label": p["cap_label"],
            "reload": p["reload"]["status"], "reload_label": p["reload_label"],
            "increases": p["increases"]["status"], "increases_label": p["increases_label"],
            "lag": p["lag"]["status"],
        } for p in providers]
        self.page(
            "self-check.html", selfcheck.PATH,
            title=selfcheck.TITLE,
            description=f"{selfcheck.QUESTION} Answer four questions about your own settings and compare them "
                        "with the provider's own documentation. A self-check, not a test of the provider.",
            heading=selfcheck.TITLE, question=selfcheck.QUESTION,
            notice=selfcheck.NOTICE, planned=selfcheck.PLANNED, privacy=selfcheck.PRIVACY,
            no_secrets=selfcheck.NO_SECRETS,
            currency_note=selfcheck.CURRENCY_NOTE,
            states=[(key, s["label"], s["meaning"]) for key, s in selfcheck.STATES.items()],
            checks=[{**c, "default": selfcheck.default_answer(c)} for c in selfcheck.CHECKS],
            choices=[(p["id"], p["name"]) for p in export["providers"]],
            rows=rows,
            method_anchor=mdx.slugify(selfcheck.METHOD_SECTION),
        )

    def build_changes(self, providers: list[dict], incidents: list[dict]) -> list[dict]:
        names = {f"provider:{p['id']}": (p["name"], f"providers/#{p['anchor']}") for p in providers}
        names.update({f"incident:{i['id']}": (i["title"], i["path"]) for i in incidents})
        items: list[dict] = []
        for rel in self.releases:
            anchor = "v" + mdx.slugify(rel.version)
            body = self.md(rel.body, "CHANGELOG.md", "changes/", used_ids={anchor})
            feed_body = self.md(rel.body, "CHANGELOG.md", "", used_ids=set())
            items.append({
                "kind": "release", "date": rel.date, "anchor": anchor,
                "title": f"Dataset version {rel.version}",
                "html": body.html,
                "feed_html": absolutize(feed_body.html, self.cfg.base_url),
            })
        for n, event in enumerate(self.watch.events):
            owners = [(names[o][0], names[o][1]) for o in event["owners"] if o in names]
            anchor = f"docs-{event['date'].isoformat()}-{mdx.slugify(event['url'])[-40:].strip('-')}"
            items.append({
                "kind": "docs", "date": event["date"], "anchor": anchor,
                "title": "Source page changed: " + (", ".join(name for name, _ in owners) or event["url"]),
                "event": event, "owners": owners,
            })
        items.sort(key=lambda i: (i["date"], i["kind"] == "release", i["anchor"]), reverse=True)
        intro = self.md(self.changelog_intro, "CHANGELOG.md", "changes/").html
        self.page(
            "changes.html", "changes/",
            title="What changed",
            description="A dated log of changes to the dataset and of changes found in the source pages by the "
                        "weekly doc watch. Also available as an Atom feed.",
            items=items, intro=intro, watch=self.watch,
            watched_count=len(self.watch.sources),
            source_count=len({s["url"] for p in providers for s in p["sources"]}
                             | {s["url"] for i in incidents for s in i["sources"]}),
        )
        return items

    def build_documents(self) -> None:
        forms = self.issue_forms()
        for source, path, description in [
            ("METHODOLOGY.md", "method/", "How the facts are collected, dated and re-checked."),
            ("CORRECTIONS.md", "corrections/", "How anyone, including providers, can report an error, "
                                               "and the public log of corrections."),
            ("SECURITY.md", "security/", "How to report a security problem privately, what we check, "
                                         "and what the site does not collect: no cookies, no analytics, no tracking."),
        ]:
            title, body = mdx.title_and_body(self.read(source), source)
            body, uses_forms = site_only(body, source)
            rendered = self.md(body, source, path)
            html = str(rendered.html)
            if uses_forms:
                partial = self.env.get_template("_issue_forms.html").render(forms=forms, cfg=self.cfg)
                html = html.replace(f"<p>{PARTIAL_MARK}</p>", partial)
            self.page("document.html", path, title=mdx.plain_text(title), description=description,
                      heading=mdx.plain_text(title), body=Markup(html), source=source,
                      toc=[(slug, text) for level, slug, text in rendered.headings if level == 2])

    def issue_forms(self) -> list[dict]:
        """The issue forms in .github/ISSUE_TEMPLATE, read from their own front matter."""
        forms = []
        for path in sorted((self.root / ".github" / "ISSUE_TEMPLATE").glob("*.md")):
            text = path.read_text(encoding="utf-8")
            m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
            if not m:
                continue
            front = yaml.safe_load(m[1])
            forms.append({
                "name": front["name"], "about": front["about"],
                "url": f"{self.cfg.repo_url}/issues/new?template={path.name}",
            })
        if not forms:
            raise data.DataError(".github/ISSUE_TEMPLATE: no issue forms found")
        return forms

    def build_extras(self, changes: list[dict]) -> None:
        cfg = self.cfg
        pages = sorted(p[: -len("index.html")] for p in self.written if p.endswith("index.html"))
        updated = max((i["date"] for i in changes), default=self.dataset()["date"])
        feed = self.env.get_template("feed.xml").render(cfg=cfg, items=changes, updated=updated)
        self.write("feed.xml", feed)
        self.write("sitemap.xml", self.env.get_template("sitemap.xml").render(cfg=cfg, pages=pages))
        self.write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {cfg.base_url}sitemap.xml\n")
        # The 404 page is shown at any address, so its links start from the site's root path.
        root_path = urlsplit(cfg.base_url).path
        not_found = self.env.get_template("404.html").render(
            cfg=cfg, nav=NAV, url=lambda path="": root_path + path, page_path="404.html",
            canonical=cfg.base_url + "404.html", title="Page not found",
            description="There is no page at this address. Use the links on this page to find the checklist, the provider facts and the incident library.", today=self.today, dataset=self.dataset(),
            watch_last_run=self.watch_last_run, stale_after_days=cfg.stale_after_days)
        self.write("404.html", not_found)
        # GitHub Pages serves files and folders that start with "_" only when this file exists.
        self.write(".nojekyll", "")
        if cfg.custom_domain:
            self.write("CNAME", cfg.custom_domain + "\n")


PARTIAL_MARK = "SITE-PARTIAL-ISSUE-FORMS"
_SITE_ONLY = re.compile(
    r"<!-- site:issue-forms-start -->.*?<!-- site:issue-forms-end -->", re.S)


def site_only(markdown: str, source: str) -> tuple[str, bool]:
    """Swap a marked block for the list of issue forms.

    CORRECTIONS.md tells readers to use an issue form. The block between the two markers is
    replaced on the site by the issue forms read from .github/ISSUE_TEMPLATE. The Markdown
    file itself is unchanged for people reading it in the repository.
    """
    if "<!-- site:" not in markdown:
        return markdown, False
    out, n = _SITE_ONLY.subn(f"\n\n{PARTIAL_MARK}\n\n", markdown)
    if n != 1 or "<!-- site:" in out:
        raise data.DataError(f"{source}: unmatched '<!-- site:issue-forms-start -->' / '-end -->' markers")
    return out, True


def absolutize(html: Markup, base_url: str) -> str:
    """Make site-relative links absolute, for the feed. Returns plain text, to be escaped."""
    def fix(m: re.Match) -> str:
        href = m.group(1)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I) or href.startswith("#"):
            return m.group(0)
        return f'href="{base_url}{href.lstrip("./")}"'
    return str(re.sub(r'href="([^"]*)"', fix, str(html)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=pathlib.Path, default=ROOT, help="repository to build from")
    ap.add_argument("--out", type=pathlib.Path, help="output folder (default: ROOT/_site)")
    ap.add_argument("--today", help="build date, YYYY-MM-DD (default: today, UTC)")
    ap.add_argument("--watch-last-run", help="date of the newest doc watch run, YYYY-MM-DD, if known")
    ap.add_argument("--check", action="store_true", help="check the data files and write nothing")
    args = ap.parse_args(argv)
    try:
        today = data.parse_date(args.today, "--today") if args.today else dt.datetime.now(dt.timezone.utc).date()
        run = data.parse_date(args.watch_last_run, "--watch-last-run") if args.watch_last_run else None
        site = Site(args.root.resolve(), (args.out or args.root / "_site").resolve(), today, run)
        if args.check:
            print("data files agree")
            return 0
        site.build()
    except (data.DataError, mdx.MarkdownError) as exc:
        print(f"build failed: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {len(site.written)} files to {site.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

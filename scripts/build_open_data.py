#!/usr/bin/env python3
"""Write machine-readable copies of the NightCapster data files, and the site's llms.txt.

The site build (scripts/build_site.py) calls this module to write three files into the
built site:

  data/providers.json   data/providers.yaml, unchanged, inside a small wrapper
  data/incidents.json   incidents/incidents.yaml, unchanged, inside a small wrapper
  llms.txt              a short guide to the site for AI assistants (llmstxt.org format)

Each JSON file is a faithful export: every key and value of the YAML file, as the YAML
loader reads it, under "contents". The wrapper only adds where the data came from, its
dates, its license and the site address. Nothing is reworded and no fact is added.

Reads local files only. Takes no API keys and makes no network calls.
Licensed MIT (see LICENSES/MIT.txt).

Usage:  python3 scripts/build_open_data.py --check
        Checks the built site in _site/: both JSON files parse and hold exactly what the
        YAML files hold, the wrappers are right, and llms.txt exists and every link in it
        resolves in the built site. Exit 1 with a plain message if anything is out of sync.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys
from urllib.parse import unquote, urlsplit

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import nc_data as data  # noqa: E402
import nc_selfcheck as selfcheck  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

PROVIDERS_SOURCE = "data/providers.yaml"
INCIDENTS_SOURCE = "incidents/incidents.yaml"
PROVIDERS_JSON = "data/providers.json"
INCIDENTS_JSON = "data/incidents.json"
LLMS_TXT = "llms.txt"

# The license of the data, in the words of the LICENSE file (section 1).
DATA_LICENSE = "Creative Commons Attribution 4.0 International (CC BY 4.0)"
DATA_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"


def _plain(value):
    """Turn YAML values into JSON values without changing them: dates become YYYY-MM-DD text."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, (dt.datetime, dt.date)):
        return value.isoformat()
    return value


def read_yaml(root: pathlib.Path, source: str):
    return _plain(yaml.safe_load((root / source).read_text(encoding="utf-8")))


def wrapper(root: pathlib.Path, cfg, *, dataset: str, source: str, dates: dict, path: str) -> dict:
    return {
        "dataset": dataset,
        "source": source,
        **dates,
        "license": DATA_LICENSE,
        "license_url": DATA_LICENSE_URL,
        "canonical_url": cfg.base_url,
        "file_url": cfg.base_url + path,
        "about": f"The whole of {source}, unchanged, under 'contents'. The other fields say where it "
                 "came from, its dates, its license and the site address.",
        "contents": read_yaml(root, source),
    }


def providers_export(root: pathlib.Path, cfg) -> dict:
    p = read_yaml(root, PROVIDERS_SOURCE)
    return wrapper(root, cfg, dataset=f"{cfg.site_name} provider facts", source=PROVIDERS_SOURCE,
                   dates={"dataset_version": p["dataset_version"], "dataset_date": p["dataset_date"],
                          "verified_on": p["verified_on"]},
                   path=PROVIDERS_JSON)


def incidents_export(root: pathlib.Path, cfg) -> dict:
    i = read_yaml(root, INCIDENTS_SOURCE)
    return wrapper(root, cfg, dataset=f"{cfg.site_name} incident index", source=INCIDENTS_SOURCE,
                   dates={"last_verified": i["last_verified"]},
                   path=INCIDENTS_JSON)


def to_json(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1) + "\n"


def readme_promise(root: pathlib.Path) -> str:
    """The one-sentence promise: the README's bold first paragraph, as the home page uses it."""
    text = (root / "README.md").read_text(encoding="utf-8")
    body = text.split("\n", 1)[1] if text.startswith("# ") else text
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body.strip()) if p.strip()]
    if not paragraphs or not re.fullmatch(r"\*\*(.+)\*\*", paragraphs[0], re.S):
        raise data.DataError("README.md: the first paragraph must be the one-sentence promise in **bold**")
    return " ".join(paragraphs[0][2:-2].split())


def llms_txt(root: pathlib.Path, cfg, incidents: list[dict]) -> str:
    base = cfg.base_url
    lines = [
        f"# {cfg.site_name}",
        "",
        f"> {readme_promise(root)}",
        "",
        "Every fact has a source link and a last verified date. Nothing here is a score, grade or ranking. "
        "The data and documentation are licensed " + DATA_LICENSE + ".",
        "",
        "## Guide",
        "",
        f"- [Home]({base}): the one-sentence promise, the largest reported incidents and the providers covered.",
        f"- [Checklist]({base}checklist/): a step-by-step list for checking each AI provider's spending settings by hand.",
        f"- [Wake-Up Call]({base}wake-up-call/): a calculator of the maximum possible charge before a provider's "
        "documented controls stop spend. A model, not a prediction.",
        f"- [{selfcheck.TITLE}]({base}{selfcheck.PATH}): four questions about your own settings, each compared "
        "with the provider's own documentation. A self-check, not a test of the provider.",
        f"- [Provider facts]({base}providers/): what each provider's own documentation says about spending caps, "
        "alert-only budgets and auto-reload, with sources and dates.",
        f"- [Incident library]({base}incidents/): reported cases of runaway AI API bills, each linked to the reporting "
        "it comes from.",
    ]
    for inc in incidents:
        lines.append(f"  - [{inc['title']}]({base}{inc['path']})")
    lines += [
        f"- [What changed]({base}changes/): a dated log of changes to the dataset and to the source pages.",
        "",
        "## Data",
        "",
        f"- [Provider facts as JSON]({base}{PROVIDERS_JSON}): the whole of {PROVIDERS_SOURCE}, unchanged, "
        "with its source, dates, license and site address.",
        f"- [Incident index as JSON]({base}{INCIDENTS_JSON}): the whole of {INCIDENTS_SOURCE}, unchanged, "
        "with its source, dates, license and site address.",
        f"- [Wake-Up Call inputs as JSON]({base}data/wake-up-call.json): the fields, sources and dates the "
        "calculator reads.",
        "",
        "## About the project",
        "",
        f"- [Method]({base}method/): how the facts are collected, dated and re-checked.",
        f"- [Corrections]({base}corrections/): how anyone, including providers, can report an error, and the "
        "public log of corrections.",
        f"- [Security]({base}security/): how to report a security problem privately.",
        "",
    ]
    return "\n".join(lines)


def write_outputs(site, incidents: list[dict]) -> None:
    """Called by the site build. Writes the two JSON files and llms.txt, then checks them."""
    site.write(PROVIDERS_JSON, to_json(providers_export(site.root, site.cfg)))
    site.write(INCIDENTS_JSON, to_json(incidents_export(site.root, site.cfg)))
    site.write(LLMS_TXT, llms_txt(site.root, site.cfg, incidents))
    problems = check(site.root, site.out)
    if problems:
        raise data.DataError("open data out of sync: " + "; ".join(problems))


# ---------------------------------------------------------------------------
# Checking a built site


def _resolve(out: pathlib.Path, base_url: str, url: str) -> pathlib.Path | None:
    """The built file a link points at, or None if the link leaves the site."""
    parts = urlsplit(url)
    if url.startswith(base_url):
        inside = unquote(url[len(base_url):].split("#")[0].split("?")[0])
    elif parts.scheme or parts.netloc or url.startswith("/"):
        return None
    else:
        inside = unquote(parts.path)
    target = out / inside
    if inside == "" or inside.endswith("/") or target.is_dir():
        target = target / "index.html"
    return target


LLMS_LINK = re.compile(r"^\s*[-*]\s+\[([^\]]+)\]\(([^)\s]+)\)")


def check(root: pathlib.Path, out: pathlib.Path) -> list[str]:
    problems: list[str] = []
    cfg = data.load_config(root)
    expected = {
        PROVIDERS_JSON: (PROVIDERS_SOURCE, providers_export),
        INCIDENTS_JSON: (INCIDENTS_SOURCE, incidents_export),
    }
    for path, (source, make) in expected.items():
        file = out / path
        if not file.is_file():
            problems.append(f"{path} is missing from the built site")
            continue
        try:
            got = json.loads(file.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"{path} is not valid JSON: {exc}")
            continue
        if not isinstance(got, dict) or got.get("contents") != read_yaml(root, source):
            problems.append(f"{path} does not hold exactly what {source} holds")
        want = make(root, cfg)
        if got != want:
            problems.append(f"{path} differs from what the build writes from {source}")

    llms = out / LLMS_TXT
    if not llms.is_file():
        problems.append("llms.txt is missing from the site root")
        return problems
    text = llms.read_text(encoding="utf-8")
    body = [line for line in text.splitlines() if line.strip()]
    if not body or not body[0].startswith("# "):
        problems.append("llms.txt does not start with an H1 title")
    if len(body) < 2 or not body[1].startswith("> "):
        problems.append("llms.txt has no summary blockquote after the title")
    links = [m.group(2) for m in map(LLMS_LINK.match, text.splitlines()) if m]
    if not links:
        problems.append("llms.txt lists no links")
    for url in links:
        target = _resolve(out, cfg.base_url, url)
        if target is None:
            problems.append(f"llms.txt links off the site: {url}")
        elif not target.is_file():
            problems.append(f"llms.txt link does not resolve in the built site: {url}")
    for needed in (PROVIDERS_JSON, INCIDENTS_JSON, "method/", "corrections/"):
        if not any(u == cfg.base_url + needed for u in links):
            problems.append(f"llms.txt does not link {needed}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=pathlib.Path, default=ROOT, help="repository to check from")
    ap.add_argument("--out", type=pathlib.Path, help="built site to check (default: ROOT/_site)")
    ap.add_argument("--check", action="store_true", help="check the built site (the only mode)")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    out = (args.out or root / "_site").resolve()
    if not out.is_dir():
        print(f"no built site at {out}; run scripts/build_site.py first", file=sys.stderr)
        return 1
    try:
        problems = check(root, out)
    except data.DataError as exc:
        print(f"check failed: {exc}", file=sys.stderr)
        return 1
    if problems:
        for p in problems:
            print(p, file=sys.stderr)
        print("open data is out of sync; run: python3 scripts/build_site.py", file=sys.stderr)
        return 1
    print("open data is up to date: providers.json, incidents.json and llms.txt match the data files")
    return 0


if __name__ == "__main__":
    sys.exit(main())

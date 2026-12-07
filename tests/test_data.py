"""The data files must be complete and must agree with each other.

Each test below breaks one thing in a scratch copy of the repository and checks that the
build refuses to run and says why.
"""
import datetime as dt
import pathlib
import re

import pytest
import yaml

import build_site
import nc_data
from conftest import ROOT, build


def edit(path: pathlib.Path, old: str, new: str, count: int = 1) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not found in {path.name}"
    path.write_text(text.replace(old, new, count), encoding="utf-8")


def fails(repo: pathlib.Path, tmp_path: pathlib.Path, capsys, message: str) -> None:
    assert build(repo, tmp_path / "out") == 1
    assert re.search(message, capsys.readouterr().err), "the build failed, but not for the expected reason"


def test_real_data_passes():
    assert build_site.main(["--root", str(ROOT), "--check"]) == 0


def test_scratch_copy_builds(repo, tmp_path):
    assert build(repo, tmp_path / "out") == 0


def test_every_source_has_an_access_date():
    providers = nc_data.load_providers(ROOT)
    incidents = nc_data.load_incidents(ROOT)
    for p in providers["providers"]:
        for s in p["sources"]:
            assert isinstance(nc_data.source_accessed(s, p["last_verified"], p["id"]), dt.date)
    for inc in incidents["incidents"]:
        for s in inc["sources"]:
            assert s.get("accessed"), f"{inc['id']}: {s['url']} has no accessed date"


def test_incident_source_without_access_date_fails(repo, tmp_path, capsys):
    edit(repo / "incidents/incidents.yaml",
         'url: "https://www.infoq.com/news/2026/07/ai-agents-billing-guardrails/", accessed: "2026-12-06"}',
         'url: "https://www.infoq.com/news/2026/07/ai-agents-billing-guardrails/"}')
    fails(repo, tmp_path, capsys, "no access date")


def test_provider_without_last_verified_fails(repo, tmp_path, capsys):
    # A provider source takes its access date from the entry's last_verified date.
    path = repo / "data/providers.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    del data["providers"][0]["last_verified"]
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    fails(repo, tmp_path, capsys, "missing 'last_verified'")


def test_provider_without_sources_fails(repo, tmp_path, capsys):
    path = repo / "data/providers.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["providers"][3]["sources"] = []
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    fails(repo, tmp_path, capsys, "needs at least one source")


def test_source_that_is_not_https_fails(repo, tmp_path, capsys):
    edit(repo / "data/providers.yaml", 'url: "https://openrouter.ai/docs/faq"', 'url: "http://openrouter.ai/docs/faq"')
    fails(repo, tmp_path, capsys, "must be a full https:// address")


def test_stale_providers_table_fails(repo, tmp_path, capsys):
    edit(repo / "data/providers.yaml", "name: Replicate", "name: Replicate (edited)")
    fails(repo, tmp_path, capsys, "data/providers.md is out of date")


def test_unknown_status_word_fails(repo, tmp_path, capsys):
    edit(repo / "data/providers.yaml", "status: on_by_default_in_prepaid_setup", "status: probably_fine")
    fails(repo, tmp_path, capsys, "'probably_fine' is not one of")


def test_checklist_version_must_match_data(repo, tmp_path, capsys):
    edit(repo / "CHECKLIST.md", "Version 0.1.0 (2026-12-12)", "Version 0.2.0 (2026-12-12)")
    fails(repo, tmp_path, capsys, "CHECKLIST.md says version 0.2.0")


def test_changelog_must_match_data(repo, tmp_path, capsys):
    edit(repo / "CHANGELOG.md", "## [0.1.0] - 2026-12-12", "## [0.1.0] - 2026-12-13")
    fails(repo, tmp_path, capsys, "CHANGELOG.md newest release")


def test_incident_file_must_match_index(repo, tmp_path, capsys):
    edit(repo / "incidents/2026-07-bedrock-14k-day.md", "- **Reported:** 2026-07-16", "- **Reported:** 2026-07-17")
    fails(repo, tmp_path, capsys, "does not start with date_reported")


def test_incident_must_be_in_the_index_page(repo, tmp_path, capsys):
    edit(repo / "incidents/README.md", "[2026-07-bedrock-14k-day](2026-07-bedrock-14k-day.md)", "2026-07-bedrock-14k-day")
    fails(repo, tmp_path, capsys, "does not list incident 2026-07-bedrock-14k-day")


def test_missing_incident_file_fails(repo, tmp_path, capsys):
    (repo / "incidents/2026-02-gemini-82k.md").unlink()
    fails(repo, tmp_path, capsys, "does not exist")


def test_cname_must_match_config(repo, tmp_path, capsys):
    (repo / "CNAME").write_text("other.example\n", encoding="utf-8")
    fails(repo, tmp_path, capsys, "CNAME does not match")


def test_missing_readme_section_fails(repo, tmp_path, capsys):
    edit(repo / "README.md", "## How we handle facts", "## Facts")
    fails(repo, tmp_path, capsys, "needs a section headed 'How we handle facts'")

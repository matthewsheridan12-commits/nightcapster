"""Open data: the JSON copies of the data files, llms.txt, and the download notes.

The JSON files must hold exactly what the YAML files hold, carry the wrapper, and the
build must stop if they are out of sync. llms.txt must exist at the site root and every
link in it must resolve in the built site.
"""
import json
import re

import yaml

import build_open_data as open_data
from conftest import ROOT, build, page_text

CONFIG = yaml.safe_load((ROOT / "site/config.yaml").read_text(encoding="utf-8"))
BASE = CONFIG["base_url"]
LICENSE = "Creative Commons Attribution 4.0 International (CC BY 4.0)"


def load(site, path):
    return json.loads((site / path).read_text(encoding="utf-8"))


def yaml_of(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def test_providers_json_matches_the_yaml_exactly(site):
    got = load(site, "data/providers.json")
    want = yaml_of("data/providers.yaml")
    assert got["contents"] == want
    assert [p["id"] for p in got["contents"]["providers"]] == [p["id"] for p in want["providers"]]
    assert json.dumps(got["contents"], sort_keys=True) == json.dumps(want, sort_keys=True)


def test_incidents_json_matches_the_yaml_exactly(site):
    got = load(site, "data/incidents.json")
    want = yaml_of("incidents/incidents.yaml")
    assert got["contents"] == want
    assert json.dumps(got["contents"], sort_keys=True) == json.dumps(want, sort_keys=True)
    ids = {i["id"] for i in got["contents"]["incidents"]}
    assert ids == {p.name for p in (site / "incidents").iterdir() if p.is_dir()}


def test_both_json_files_carry_the_wrapper(site):
    assert LICENSE in (ROOT / "LICENSE").read_text(encoding="utf-8")
    providers = load(site, "data/providers.json")
    incidents = load(site, "data/incidents.json")
    for got, source, path in [(providers, "data/providers.yaml", "data/providers.json"),
                              (incidents, "incidents/incidents.yaml", "data/incidents.json")]:
        assert got["dataset"].startswith(CONFIG["site_name"])
        assert got["source"] == source
        assert got["license"] == LICENSE
        assert got["canonical_url"] == BASE
        assert got["file_url"] == BASE + path
    p = yaml_of("data/providers.yaml")
    assert providers["dataset_version"] == p["dataset_version"]
    assert providers["dataset_date"] == p["dataset_date"]
    assert providers["verified_on"] == p["verified_on"]
    assert incidents["last_verified"] == yaml_of("incidents/incidents.yaml")["last_verified"]


def test_llms_txt_is_at_the_site_root_in_the_llms_txt_format(site):
    text = (site / "llms.txt").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.strip()]
    assert lines[0] == f"# {CONFIG['site_name']}"
    assert lines[1].startswith("> ")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    promise = " ".join(re.search(r"\*\*(.+?)\*\*", readme, re.S).group(1).split())
    assert lines[1] == "> " + promise
    assert "## " in text
    # Only the title is an H1; sections are H2.
    assert [line for line in lines if line.startswith("# ")] == [lines[0]]
    for needed in ["checklist/", "providers/", "incidents/", "wake-up-call/", "data/providers.json",
                   "data/incidents.json", "method/", "corrections/"]:
        assert f"]({BASE}{needed})" in text, needed


def test_every_llms_txt_link_resolves_in_the_built_site(site):
    text = (site / "llms.txt").read_text(encoding="utf-8")
    urls = re.findall(r"\]\(([^)\s]+)\)", text)
    assert len(urls) >= 10
    for url in urls:
        assert url.startswith(BASE), url
        inside = url[len(BASE):]
        target = site / inside
        if inside == "" or inside.endswith("/"):
            target = target / "index.html"
        assert target.is_file(), url


def test_download_notes_link_the_json_files(site):
    providers = (site / "providers/index.html").read_text(encoding="utf-8")
    incidents = (site / "incidents/index.html").read_text(encoding="utf-8")
    assert 'href="../data/providers.json"' in providers
    assert "Download the data" in page_text(site / "providers/index.html")
    assert 'href="../data/incidents.json"' in incidents
    assert "Download the data" in page_text(site / "incidents/index.html")


def test_the_check_passes_on_a_fresh_build(site):
    assert open_data.main(["--out", str(site)]) == 0


def test_the_check_fails_when_a_json_file_is_out_of_sync(site, tmp_path):
    import shutil
    out = tmp_path / "site"
    shutil.copytree(site, out)
    got = load(out, "data/providers.json")
    got["contents"]["providers"][0]["name"] = "Changed"
    (out / "data/providers.json").write_text(json.dumps(got), encoding="utf-8")
    assert open_data.main(["--out", str(out)]) == 1
    shutil.copytree(site, out, dirs_exist_ok=True)
    got = load(out, "data/incidents.json")
    got["contents"]["incidents"].pop()
    (out / "data/incidents.json").write_text(json.dumps(got), encoding="utf-8")
    assert open_data.main(["--out", str(out)]) == 1


def test_the_check_fails_when_an_llms_txt_link_is_broken(site, tmp_path):
    import shutil
    out = tmp_path / "site"
    shutil.copytree(site, out)
    path = out / "llms.txt"
    path.write_text(path.read_text(encoding="utf-8").replace(f"]({BASE}method/)", f"]({BASE}no-such-page/)"),
                    encoding="utf-8")
    assert open_data.main(["--out", str(out)]) == 1
    (out / "llms.txt").unlink()
    assert open_data.main(["--out", str(out)]) == 1


def test_the_license_in_the_json_is_the_one_license_states():
    assert LICENSE in (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert (ROOT / "LICENSES" / "CC-BY-4.0.txt").is_file()


def test_changed_data_changes_the_json(repo, tmp_path):
    import subprocess
    import sys
    path = repo / "data/providers.yaml"
    text = path.read_text(encoding="utf-8")
    assert "name: OpenAI API" in text
    path.write_text(text.replace("name: OpenAI API", "name: OpenAI API changed", 1), encoding="utf-8")
    # Regenerate the table too, or the build stops because providers.md is out of date.
    done = subprocess.run([sys.executable, str(repo / "scripts/build_providers_md.py")], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    out = tmp_path / "out"
    assert build(repo, out) == 0
    assert load(out, "data/providers.json")["contents"]["providers"][0]["name"] == "OpenAI API changed"

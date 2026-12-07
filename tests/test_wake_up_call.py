"""Wake-Up Call: the arithmetic, the export, and the page.

The model is a model of documented controls, not a prediction of a real bill. These tests
hold it to that: every figure it uses must be in the data file, an alert must never stop
spend, an unknown overshoot must stay unknown, and the reported Gemini case must follow
from sourced inputs only.
"""
import json
import pathlib
import re
import subprocess
import sys

import pytest
import yaml

import nc_data
import nc_wakeup as wakeup
from conftest import ROOT, build, page_text, squash

PROVIDERS = yaml.safe_load((ROOT / "data/providers.yaml").read_text(encoding="utf-8"))
INCIDENTS = yaml.safe_load((ROOT / "incidents/incidents.yaml").read_text(encoding="utf-8"))
GEMINI = "2026-02-gemini-82k"


@pytest.fixture(scope="module")
def export() -> dict:
    return wakeup.build_export(nc_data.load_providers(ROOT), nc_data.load_incidents(ROOT))


def provider(export: dict, pid: str) -> dict:
    return next(p for p in export["providers"] if p["id"] == pid)


def setup(p: dict, **changes) -> dict:
    """The starting setup of a provider with some choices changed."""
    choices = wakeup.default_choices(p)
    for key, value in changes.items():
        assert key in choices, f"{p['id']} has no setting '{key}'"
        choices[key] = value
    return choices


def at(p: dict, choices: dict, amounts: dict, rate: float, hours: float = wakeup.COMPARE_AT) -> dict:
    return wakeup.evaluate(p, choices, amounts, rate, hours)


def money(result: dict) -> float:
    return wakeup.cents(result["amount"])


# -- The export is the data file, and nothing else -----------------------------


def test_export_copies_the_provider_fields_as_written(export):
    assert [p["id"] for p in export["providers"]] == [p["id"] for p in PROVIDERS["providers"]]
    assert export["dataset_version"] == PROVIDERS["dataset_version"]
    assert export["dataset_date"] == PROVIDERS["dataset_date"]
    assert export["verified_on"] == PROVIDERS["verified_on"]
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        assert out["name"] == source["name"]
        assert out["last_verified"] == source["last_verified"]
        for field in wakeup.FIELDS:
            assert out["data"][field] == source[field], f"{source['id']}: {field} differs from the data file"
        assert out["sources"] == [
            {"title": s["title"], "url": s["url"], "accessed": s.get("accessed", source["last_verified"])}
            for s in source["sources"]]


def test_export_copies_the_incidents_as_written(export):
    assert [i["id"] for i in export["incidents"]] == [i["id"] for i in INCIDENTS["incidents"]]
    for source, out in zip(INCIDENTS["incidents"], export["incidents"]):
        for key in ("provider", "amount", "amount_usd", "date_of_incident", "cause", "outcome", "evidence"):
            assert out[key] == source[key], f"{source['id']}: {key} differs from incidents.yaml"
        assert out["amount_note"] == source.get("amount_note")
        assert out["usual_monthly_spend"] == source.get("usual_monthly_spend")
        assert out["sources"] == [{"title": s["title"], "url": s["url"], "accessed": s["accessed"]}
                                  for s in source["sources"]]
        if out["window"]:
            # The window is words from the incident's own 'amount', and the rate is plain division.
            assert out["window"]["phrase"] in source["amount"]
            assert out["rate_per_hour"] == source["amount_usd"] / out["window"]["hours"]
            assert float(out["rate_text"]) == pytest.approx(out["rate_per_hour"], abs=1e-6)
        else:
            assert out["rate_per_hour"] is None and out["rate_text"] is None


def test_every_figure_is_in_the_field_it_names(export):
    """No number in the model is typed in: each is found in the text of a field of the data file."""
    count = 0
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        for key, fig in out["figures"].items():
            text = wakeup.field_text(source, fig["field"], source["id"])
            assert fig["quote"] in text, f"{source['id']} {key}: {fig['quote']!r} is not in {fig['field']}"
            numbers = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", fig["quote"])]
            assert fig["value"] in numbers, f"{source['id']} {key}: {fig['value']} is not a number in {fig['quote']!r}"
            assert fig["basis"] in ("documented", "reported")
            if fig["basis"] == "reported":
                assert source["enforcement_lag"]["status"] == "reported", f"{source['id']} {key}"
            count += 1
    assert count > 10


def test_the_model_file_types_no_amounts():
    source = (ROOT / "scripts/nc_wakeup.py").read_text(encoding="utf-8")
    assert not re.search(r"\$\s?\d", source), "scripts/nc_wakeup.py contains a typed dollar amount"


def test_every_provider_has_a_model_and_every_model_a_provider(export):
    assert set(wakeup.MODELS) == {p["id"] for p in PROVIDERS["providers"]}
    for p in export["providers"]:
        assert p["model"]["stops"] or p["model"]["notes"], p["id"]


def test_every_rule_cites_a_field_of_its_entry(export):
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        for rule in out["model"]["stops"] + out["model"]["notes"]:
            assert rule["cites"], f"{source['id']}: a rule has no citation"
            for path in rule["cites"]:
                assert wakeup.field_text(source, path, source["id"])


def test_words_in_quotes_are_the_data_files_words(export):
    """Anything the model puts in double quotes must be wording that the data file uses."""
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        corpus = " ".join(" ".join(str(v).split()) for v in _leaves({f: source[f] for f in wakeup.FIELDS}))
        texts = [s["label"] for s in out["model"]["settings"]]
        texts += [o["label"] for s in out["model"]["settings"] for o in s["options"]]
        texts += [n["text"] for n in out["model"]["notes"]]
        for s in out["model"]["stops"]:
            texts += [s["label"], s["overshoot"]["text"], *s["caveats"]]
        for text in texts:
            for quoted in re.findall(r'"([^"]+)"', text):
                assert quoted in corpus, f"{source['id']}: the model quotes {quoted!r}, which the data file does not say"


def _leaves(value):
    if isinstance(value, dict):
        for v in value.values():
            yield from _leaves(v)
    elif isinstance(value, list):
        for v in value:
            yield from _leaves(v)
    else:
        yield value


def test_published_files_match_the_export(site, export):
    published = json.loads((site / "data/wake-up-call.json").read_text(encoding="utf-8"))
    assert published == json.loads(json.dumps(export))
    script = (site / "assets/js/wake-up-call-data.js").read_text(encoding="utf-8")
    m = re.search(r"^window\.NIGHTCAPSTER_WAKE_UP_CALL = (.*);$", script, re.M)
    assert m, "the data script does not hold the export"
    assert json.loads(m.group(1)) == published, "the page's baked data differs from the JSON anyone can download"
    examples = json.loads((site / "data/wake-up-call-examples.json").read_text(encoding="utf-8"))
    assert examples == json.loads(json.dumps(wakeup.build_examples(export)))
    assert len(examples["examples"]) > len(export["providers"])


def test_changing_the_data_changes_the_calculator(repo, tmp_path):
    path = repo / "data/providers.yaml"
    text = path.read_text(encoding="utf-8")
    assert text.count("Tier 1 $250,") == 1
    path.write_text(text.replace("Tier 1 $250,", "Tier 1 $300,"), encoding="utf-8")
    subprocess.run([sys.executable, str(repo / "scripts/build_providers_md.py")], check=True, capture_output=True)
    out = tmp_path / "out"
    assert build(repo, out) == 0
    google = provider(json.loads((out / "data/wake-up-call.json").read_text(encoding="utf-8")), "google")
    assert google["figures"]["tier1_cap"]["value"] == 300
    assert money(at(google, setup(google), {}, 1000)) == 300
    assert "Tier 1 cap, a month: US$300" in page_text(out / "wake-up-call/index.html")


def test_a_figure_that_leaves_the_data_stops_the_build(repo, tmp_path, capsys):
    """If the data file stops stating a figure, the build fails; nobody gets to type it back in."""
    path = repo / "data/providers.yaml"
    text = path.read_text(encoding="utf-8")
    assert "Maximum prepaid credits are $5,000." in text
    path.write_text(text.replace("Maximum prepaid credits are $5,000.", "Prepaid credits have a maximum."),
                    encoding="utf-8")
    subprocess.run([sys.executable, str(repo / "scripts/build_providers_md.py")], check=True, capture_output=True)
    assert build(repo, tmp_path / "out") == 1
    err = capsys.readouterr().err
    assert "prepaid_max" in err and "auto_reload.detail" in err and "Do not type the figure in" in err


def test_a_quote_that_leaves_the_data_stops_the_build(repo, tmp_path, capsys):
    path = repo / "data/providers.yaml"
    text = path.read_text(encoding="utf-8")
    assert '"A recharge limit is not an API usage limit."' in text
    path.write_text(text.replace('"A recharge limit is not an API usage limit."', '"A recharge limit is separate."'),
                    encoding="utf-8")
    subprocess.run([sys.executable, str(repo / "scripts/build_providers_md.py")], check=True, capture_output=True)
    assert build(repo, tmp_path / "out") == 1
    assert "which is not in the cited data" in capsys.readouterr().err


# -- The arithmetic ----------------------------------------------------------------


def test_with_nothing_switched_on_spend_is_the_rate_times_the_time(export):
    openai = provider(export, "openai")
    for hours in wakeup.WINDOWS:
        result = at(openai, setup(openai), {}, 37.5, hours)
        assert result["state"] == "no_stop" and result["amount"] == 37.5 * hours and not result["unknown_overshoot"]


ALERTS_ONLY = [
    ("openai", {"hard_limit": "off"}),
    ("google", {"tier": "none", "budget": "alerts"}),
    ("azure", {"control": "alerts"}),
    ("aws_bedrock", {"budget": "alerts"}),
    ("groq", {"limit": "alerts"}),
    ("fireworks", {"account": "enterprise"}),
]


@pytest.mark.parametrize("pid, changes", ALERTS_ONLY, ids=[a[0] for a in ALERTS_ONLY])
def test_an_alerts_only_budget_never_stops_spend(export, pid, changes):
    p = provider(export, pid)
    choices = setup(p, **changes)
    result = at(p, choices, {a["id"]: 1.0 for a in p["model"]["amounts"]}, 1000)
    assert result["state"] == "no_stop" and money(result) == 1000 * wakeup.COMPARE_AT
    reasons = [n for n in p["model"]["notes"] if n["no_stop"] and wakeup.matches(n["when"], choices)]
    assert reasons, f"{pid}: the page would not say why nothing stops spend"
    cited = {path for n in reasons for path in n["cites"]}
    assert any(path.startswith("alert_only_budgets") for path in cited), f"{pid}: the alert statement is not cited"
    # The data file must actually describe alerts in prose for this provider.
    source = next(s for s in PROVIDERS["providers"] if s["id"] == pid)
    assert isinstance(source["alert_only_budgets"], str)


def test_no_alert_choice_is_offered_where_alerts_are_not_documented(export):
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        if isinstance(source["alert_only_budgets"], dict):
            assert source["alert_only_budgets"]["status"] == "not_documented"
            labels = " ".join(o["label"].lower() for s in out["model"]["settings"] for o in s["options"])
            assert "alert" not in labels, f"{source['id']} offers an alert choice the data does not document"
            said = " ".join(n["text"] for n in out["model"]["notes"] if not n["when"])
            assert "not documented" in said or "No " in said, f"{source['id']} does not say alerts are not documented"


def test_a_cap_binds_only_when_it_is_switched_on(export):
    openai = provider(export, "openai")
    off = at(openai, setup(openai), {"hard_limit_amount": 400.0}, 1000)
    on = at(openai, setup(openai, hard_limit="on"), {"hard_limit_amount": 400.0}, 1000)
    assert off["state"] == "no_stop" and money(off) == 48000
    assert on["binding"] == "hard_limit" and money(on) == 400


def test_a_monthly_cap_still_bounds_a_short_window(export):
    openai = provider(export, "openai")
    choices = setup(openai, hard_limit="on")
    assert at(openai, choices, {"hard_limit_amount": 400.0}, 100, 1)["state"] == "not_reached"
    assert money(at(openai, choices, {"hard_limit_amount": 400.0}, 100, 1)) == 100
    assert money(at(openai, choices, {"hard_limit_amount": 400.0}, 100, 24)) == 400


def test_documented_lag_without_a_figure_is_unknown_not_zero(export):
    """OpenAI documents that enforcement is not instant and gives no figure."""
    source = next(s for s in PROVIDERS["providers"] if s["id"] == "openai")
    assert source["enforcement_lag"]["status"] == "documented" and "No figure is given" in source["enforcement_lag"]["detail"]
    openai = provider(export, "openai")
    assert openai["figures"] == {}, "no number may be attached to OpenAI's lag"
    result = at(openai, setup(openai, hard_limit="on"), {"hard_limit_amount": 400.0}, 1000)
    assert result["state"] == "stopped_unknown" and result["unknown_overshoot"] is True
    assert money(result) == 400
    assert result["at_most"] == 1000 * wakeup.COMPARE_AT      # the only honest upper limit is the rate itself
    stop = next(s for s in openai["model"]["stops"] if s["id"] == "hard_limit")
    assert stop["overshoot"] == {**stop["overshoot"], "kind": "unknown", "basis": "documented_no_figure", "figure": None}


def test_every_stop_without_a_lag_figure_is_marked_unknown(export):
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        status = source["enforcement_lag"]["status"]
        for stop in out["model"]["stops"]:
            over = stop["overshoot"]
            if over["kind"] == "lag":
                fig = out["figures"][over["figure"]]
                assert fig["field"].startswith("enforcement_lag"), f"{source['id']}: lag must come from enforcement_lag"
                assert fig["unit"] in ("minutes", "hours") and fig["group"] == "lag"
                assert over["basis"] == fig["basis"] == ("reported" if status == "reported" else "documented")
            else:
                assert over["basis"] in ("documented_no_figure", "not_documented")
                assert "unknown" in over["text"], f"{source['id']} {stop['id']}: must say the overshoot is unknown"
        if status == "not_documented":
            assert all(s["overshoot"]["kind"] == "unknown" for s in out["model"]["stops"]), source["id"]


def test_a_documented_lag_figure_is_added_at_the_rate(export):
    groq = provider(export, "groq")
    low, high = groq["figures"]["lag_low"], groq["figures"]["lag_high"]
    assert (low["value"], high["value"], high["unit"]) == (10, 15, "minutes")
    result = at(groq, setup(groq, limit="on"), {"limit_amount": 400.0}, 60)
    assert result["state"] == "stopped" and not result["unknown_overshoot"]
    assert money(result) == 400 + 60 * 15 / 60                 # the longer documented delay
    # Before the cap is reached, the lag adds nothing.
    assert money(at(groq, setup(groq, limit="on"), {"limit_amount": 400.0}, 60, 1)) == 60


def test_reported_lag_is_used_and_labelled_reported(export):
    source = next(s for s in PROVIDERS["providers"] if s["id"] == "aws_bedrock")
    assert source["enforcement_lag"]["status"] == "reported"
    aws = provider(export, "aws_bedrock")
    fig = aws["figures"]["reported_lag"]
    assert (fig["value"], fig["unit"], fig["basis"]) == (24, "hours", "reported")
    stop = next(s for s in aws["model"]["stops"] if s["id"] == "block")
    assert stop["overshoot"]["basis"] == "reported" and "Reported, not documented" in stop["overshoot"]["text"]
    choices = setup(aws, account="member", budget="block")
    assert money(at(aws, choices, {"budget_amount": 400.0}, 100)) == 400 + 100 * 24
    assert money(at(aws, choices, {"budget_amount": 400.0}, 10, 24)) == 240      # not reached within a day
    # The block does not apply in a standalone or management account.
    for account in ("standalone", "management"):
        assert at(aws, setup(aws, account=account, budget="block"), {"budget_amount": 400.0}, 10)["state"] == "no_stop"


def test_display_delay_is_not_an_enforcement_delay(export):
    """Google's cost graphs can take up to 24 hours to update. That must never delay a stop."""
    google = provider(export, "google")
    graph = google["figures"]["graph_delay"]
    assert (graph["value"], graph["unit"], graph["group"]) == (24, "hours", "display")
    assert all(s["overshoot"]["figure"] != "graph_delay" for s in google["model"]["stops"])
    assert all(n["rate_times"] != "graph_delay" for n in google["model"]["notes"])
    result = at(google, setup(google, tier="none", project_cap="on"), {"project_cap_amount": 400.0}, 60)
    assert money(result) == 400 + 60 * google["figures"]["project_cap_lag"]["value"] / 60
    azure = provider(export, "azure")
    # Azure's two delays are notes with a worked amount. Neither is added to a figure.
    assert all(s["overshoot"]["kind"] == "unknown" for s in azure["model"]["stops"])
    assert {n["rate_times"] for n in azure["model"]["notes"] if n["rate_times"]} == {"change_lag", "budget_eval"}


def test_prepaid_maximum_bounds_a_prepaid_setup(export):
    google = provider(export, "google")
    limit = google["figures"]["prepaid_max"]["value"]
    choices = setup(google, billing="prepay", tier="none", budget="none")
    for typed in ({}, {"prepaid_credits": 9_000_000.0}):
        result = at(google, choices, typed, 1000)
        assert result["binding"] == "prepaid" and money(result) == limit
    assert money(at(google, choices, {"prepaid_credits": 40.0}, 1000)) == 40
    # The stop is marked as the model's reading, because the data file does not quote what happens at zero.
    stop = next(s for s in google["model"]["stops"] if s["id"] == "prepaid")
    assert "model's reading" in " ".join(stop["caveats"])


def test_auto_reload_removes_a_prepaid_balance_as_a_stop(export):
    cases = [("google", {"billing": "prepay", "tier": "none", "budget": "none"}, "auto_reload"),
             ("perplexity", {}, "auto_reload"), ("together", {}, "auto_recharge"),
             ("mistral", {"billing": "prepaid"}, "auto_recharge"), ("replicate", {"billing": "prepaid"}, "auto_reload"),
             ("openrouter", {}, "auto_topup")]
    for pid, changes, key in cases:
        p = provider(export, pid)
        amounts = {a["id"]: 400.0 for a in p["model"]["amounts"]}
        assert at(p, setup(p, **changes, **{key: "on"}), amounts, 1000)["state"] == "no_stop", pid
        off = at(p, setup(p, **changes, **{key: "off"}), amounts, 1000)
        assert off["state"] == "stopped_unknown" and money(off) == 400, pid


def test_a_reload_limit_is_not_a_usage_limit(export):
    """OpenAI: 'A recharge limit is not an API usage limit.' No reload choice may bound spend."""
    openai = provider(export, "openai")
    for choice in ("on", "on_limit", "off"):
        result = at(openai, setup(openai, reload=choice), {"hard_limit_amount": 400.0}, 1000)
        assert result["state"] == "no_stop" and money(result) == 48000, choice
    said = next(n for n in openai["model"]["notes"] if n["when"] == [{"reload": "on_limit"}])
    assert "A recharge limit is not an API usage limit." in said["text"]


def test_xai_prepaid_credits_and_top_up_maximum_add_up(export):
    xai = provider(export, "xai")
    amounts = {"credits": 100.0, "topup_max": 250.0, "postpaid_limit": 1000.0}
    assert money(at(xai, setup(xai), amounts, 1000)) == 100
    assert money(at(xai, setup(xai, auto_topup="on"), amounts, 1000)) == 350
    assert money(at(xai, setup(xai, billing="invoiced"), amounts, 1000)) == 1100
    assert money(at(xai, setup(xai, billing="invoiced", auto_topup="on"), amounts, 1000)) == 1350


def test_automatic_increases_wait_for_the_documented_conditions(export):
    """An automatic tier increase is an assumption, off to begin with, and never a setting to 'change'."""
    seen = set()
    for source, out in zip(PROVIDERS["providers"], export["providers"]):
        for s in out["model"]["settings"]:
            if s["assumption"]:
                seen.add(source["id"])
                assert s["default"] == "none" and not s["changeable"], f"{source['id']} {s['id']}"
                assert s["label"].startswith("Assumption:")
                assert source["automatic_limit_increases"]["status"] == "documented"
    assert seen == {"google", "anthropic"}
    # OpenAI is partly documented and Fireworks gives no tier amounts: no tier rule is filled in for either.
    for pid in ("openai", "fireworks"):
        assert not any("tier" in s["id"] for s in provider(export, pid)["model"]["stops"])

    google = provider(export, "google")
    f = google["figures"]
    assert (f["tier2_paid"]["value"], f["tier2_days"]["value"]) == (100, 3)
    assert (f["tier3_paid"]["value"], f["tier3_days"]["value"]) == (1000, 30)
    assert f["tier3_days"]["value"] * 24 > wakeup.COMPARE_AT, "a new account cannot wait out Tier 3 inside the window"
    assert f["tier2_days"]["value"] * 24 > wakeup.COMPARE_AT, "a new account cannot wait out Tier 2 inside the window"
    rate = 10_000
    assert money(at(google, setup(google), {}, rate)) == f["tier1_cap"]["value"]
    assert money(at(google, setup(google, upgrades="t2"), {}, rate)) == f["tier2_cap"]["value"]
    assert money(at(google, setup(google, upgrades="t3"), {}, rate)) == f["tier3_cap_high"]["value"]
    assert money(at(google, setup(google, tier="t2"), {}, rate)) == f["tier2_cap"]["value"]
    assert money(at(google, setup(google, tier="t2", upgrades="t3"), {}, rate)) == f["tier3_cap_high"]["value"]

    anthropic = provider(export, "anthropic")
    a = anthropic["figures"]
    assert money(at(anthropic, setup(anthropic), {}, rate)) == a["start_cap"]["value"]
    assert money(at(anthropic, setup(anthropic, tier_move="up"), {}, rate)) == a["build_cap"]["value"]
    assert money(at(anthropic, setup(anthropic, tier="build", tier_move="up"), {}, rate)) == a["scale_cap"]["value"]
    # "Your own lower limit is not raised by this."
    own = at(anthropic, setup(anthropic, own_limit="on", tier_move="up"), {"own_limit_amount": 400.0}, rate)
    assert own["binding"] == "own_limit" and money(own) == 400
    assert at(anthropic, setup(anthropic, tier="custom"), {}, rate)["state"] == "no_stop"


def test_a_known_limit_bounds_an_unknown_overshoot(export):
    """Tier cap (overshoot unknown) with a project cap (about 10 minutes): the figure is the lower cap, and
    the project cap's known lag is the most it can be."""
    google = provider(export, "google")
    result = at(google, setup(google, project_cap="on"), {"project_cap_amount": 400.0}, 600)
    assert result["state"] == "stopped_unknown" and result["binding"] == "tier1"
    assert money(result) == 250 and wakeup.cents(result["at_most"]) == 400 + 600 * 10 / 60
    lower = at(google, setup(google, project_cap="on"), {"project_cap_amount": 40.0}, 600)
    assert lower["state"] == "stopped" and lower["binding"] == "project_cap" and money(lower) == 40 + 100


def test_a_missing_amount_is_asked_for_not_guessed(export):
    openai = provider(export, "openai")
    result = at(openai, setup(openai, hard_limit="on"), {}, 1000)
    assert result["state"] == "needs_amount" and result["amount"] is None and result["missing"] == ["hard_limit_amount"]
    deepseek = provider(export, "deepseek")
    assert at(deepseek, setup(deepseek), {}, 1000)["state"] == "needs_amount"


def test_figures_never_fall_as_the_window_grows_and_never_pass_the_rate(export):
    examples = wakeup.build_examples(export)["examples"]
    assert len(examples) > 100
    checked = 0
    for example in examples:
        amounts = [w["amount"] for w in example["windows"]]
        if None in amounts:
            assert all(w["state"] == "needs_amount" for w in example["windows"])
            continue
        assert amounts == sorted(amounts), example["label"]
        for w in example["windows"]:
            free = wakeup.cents(float(example["rate"]) * w["hours"])
            assert w["amount"] <= w["at_most"] <= free, f"{example['provider']}: {example['label']}"
            assert w["unknown_overshoot"] == (w["state"] == "stopped_unknown")
            checked += 1
    assert checked > 300


# -- The one setting that helps most ---------------------------------------------------


def test_best_single_change_finds_the_biggest_drop(export):
    openai = provider(export, "openai")
    found = wakeup.best_single_change(openai, setup(openai), {"hard_limit_amount": 400.0}, 1000)
    assert (found["best"]["setting"], found["best"]["option"]) == ("hard_limit", "on")
    assert found["best"]["saving"] == 48000 - 400
    # Changing the reload choice changes nothing, and the page must not claim otherwise.
    assert found["tried"] == 3

    google = provider(export, "google")
    amounts = {"prepaid_credits": 900.0, "project_cap_amount": 400.0, "budget_cap_amount": 700.0}
    found = wakeup.best_single_change(google, setup(google, tier="none"), amounts, 1000)
    # Project cap: 400 + ten minutes at the rate = 566.67. Spend cap budget: 700. Prepay: 900.
    assert (found["best"]["setting"], found["best"]["option"]) == ("project_cap", "on")
    assert found["best"]["saving"] == wakeup.cents(48000 - (400 + 1000 * 10 / 60))


def test_best_single_change_says_so_when_nothing_helps(export):
    deepseek = provider(export, "deepseek")
    found = wakeup.best_single_change(deepseek, setup(deepseek), {"balance": 400.0}, 1000)
    assert found["best"] is None and found["tried"] == 0       # the data covers no setting to change
    azure = provider(export, "azure")
    found = wakeup.best_single_change(azure, setup(azure), {}, 1000)
    assert found["best"] is None
    assert [(n["setting"], n["option"]) for n in found["needs"]] == [("control", "block_resource")]
    # A block set on a project is offered, and does not lower the figure: it does not block chat completions.
    assert found["tried"] == 3


def test_best_single_change_never_proposes_an_assumption_or_account_state(export):
    for example in wakeup.build_examples(export)["examples"]:
        if not example["best"]:
            continue
        p = provider(export, example["provider"])
        s = next(s for s in p["model"]["settings"] if s["id"] == example["best"]["setting"])
        assert s["changeable"] and not s["assumption"], f"{p['id']}: proposed '{s['id']}'"
        assert example["best"]["saving"] >= 0


def test_a_known_limit_on_an_unknown_overshoot_counts_as_an_improvement(export):
    google = provider(export, "google")
    found = wakeup.best_single_change(google, setup(google), {"project_cap_amount": 250.0}, 1000)
    assert (found["best"]["setting"], found["best"]["option"]) == ("project_cap", "on")
    assert found["best"]["saving"] == 0 and found["best"]["result"]["unknown_overshoot"]
    assert wakeup.cents(found["best"]["result"]["at_most"]) < wakeup.cents(found["base"]["at_most"])


# -- The reported Gemini case: US$82,314.44 in 48 hours -------------------------------------


def test_gemini_82k_follows_from_sourced_inputs_only(export):
    """Run the model on incident 2026-02-gemini-82k using only that incident and the google entry.

    Nothing below is tuned. Every number comes from incidents/incidents.yaml or from the text of
    the google entry in data/providers.yaml. If a later change to either file means a result
    below no longer follows, this test fails and the message says which fact moved. The answer
    then is to re-read the sources and change the data or this test's expectation, with the
    reason written here and in METHODOLOGY.md. It is never to adjust a constant until it passes.

    What the sources support, and what this test asserts:

    1. With no hard cap in place, Postpay and an alerts-only budget, nothing documented stops
       spend, so the 48-hour figure equals the reported amount. This is the one setup that
       reproduces the reported case. It does not show that this is what happened: the incident
       page says a hard cap "was either not in place or not enforced here; the article does not
       say which."
    2. Prepay with auto-reload off is bounded by the documented maximum of prepaid credits, far
       below the reported amount.
    3. A Tier 1 cap with no automatic upgrade is far below it too, even with the only lag
       figure the data gives for Google (about 10 minutes, for the AI Studio project cap) added.
       The 48 hours are not lag.
    4. A capped setup with automatic upgrades cannot reach it without assumptions the sources do
       not state. That is a documented gap, recorded here and in METHODOLOGY.md, not hidden.
    """
    incident = next(i for i in export["incidents"] if i["id"] == GEMINI)
    google = provider(export, "google")
    f = google["figures"]

    # Sourced inputs.
    reported = incident["amount_usd"]
    hours = incident["window"]["hours"]
    assert incident["amount"].startswith("$82,314.44") and reported == 82314.44, "the incident's reported amount changed"
    assert incident["window"]["phrase"] == "in 48 hours" and hours == 48, "the incident's reported window changed"
    assert hours == wakeup.COMPARE_AT
    assert incident["evidence"] == "self_reported"
    rate = reported / hours                                     # about US$1,714.88 an hour, an average
    lesson = (ROOT / "incidents" / f"{GEMINI}.md").read_text(encoding="utf-8")
    assert "either not in place or not enforced here; the article does not say which" in lesson

    # 1. No cap in place, Postpay, alerts-only budget: nothing documented stops spend.
    alerts = next(p for p in PROVIDERS["providers"] if p["id"] == "google")["alert_only_budgets"]
    assert "doesn't automatically cap Google Cloud or Google Maps Platform usage or spending" in " ".join(alerts.split())
    for budget in ("alerts", "none"):
        open_setup = setup(google, billing="postpay", tier="none", project_cap="off", budget=budget)
        results = [at(google, open_setup, {}, rate, h) for h in wakeup.WINDOWS]
        assert [r["state"] for r in results] == ["no_stop"] * 3, "something now stops spend in the uncapped setup"
        assert [money(r) for r in results] == [wakeup.cents(rate), wakeup.cents(reported / 2), reported]
        assert not any(r["unknown_overshoot"] for r in results)

    # 2. Prepay with auto-reload off: bounded by the documented maximum of prepaid credits.
    assert f["prepaid_max"]["value"] == 5000 and f["prepaid_max"]["quote"] == "Maximum prepaid credits are $5,000"
    prepaid = at(google, setup(google, billing="prepay", auto_reload="off", tier="none", budget="alerts"), {}, rate)
    assert prepaid["binding"] == "prepaid" and money(prepaid) == f["prepaid_max"]["value"]
    assert money(prepaid) < reported, "prepaid credits alone could now reach the reported amount"
    # Typing a larger balance than the documented maximum changes nothing.
    assert money(at(google, setup(google, billing="prepay", tier="none"), {"prepaid_credits": reported}, rate)) == 5000

    # 3. Tier 1 cap, automatic upgrades off (the starting setup).
    assert wakeup.default_choices(google)["upgrades"] == "none", "automatic upgrades must be off to begin with"
    tier1 = at(google, setup(google, tier="t1", upgrades="none"), {}, rate)
    assert f["tier1_cap"]["value"] == 250
    assert tier1["binding"] == "tier1" and money(tier1) == 250 < reported
    # The data gives no delay figure for the tier cap, so its overshoot is unknown: not zero, not invented.
    assert tier1["state"] == "stopped_unknown" and tier1["unknown_overshoot"]
    # The only lag figure the data gives for Google is about 10 minutes, for the AI Studio project cap.
    lag = f["project_cap_lag"]
    assert (lag["value"], lag["unit"], lag["basis"]) == (10, "minutes", "documented")
    assert [k for k, fig in f.items() if fig["group"] == "lag"] == ["project_cap_lag"]
    with_lag = at(google, setup(google, tier="none", project_cap="on"), {"project_cap_amount": 250.0}, rate)
    assert with_lag["state"] == "stopped" and with_lag["binding"] == "project_cap"
    assert money(with_lag) == wakeup.cents(250 + rate * 10 / 60) == 535.81
    assert money(with_lag) < reported / 100, "ten minutes of lag is nowhere near 48 hours of spend"
    # The 24-hour cost-graph delay is a display delay and plays no part.
    assert f["graph_delay"]["group"] == "display"

    # 4. Capped, with automatic upgrades. The documented conditions cannot be met inside the window.
    assert f["tier2_days"]["value"] * 24 > hours and f["tier3_days"]["value"] * 24 > hours
    tier2 = at(google, setup(google, tier="t1", upgrades="t2"), {}, rate)
    assert tier2["binding"] == "tier2_assumed" and money(tier2) == f["tier2_cap"]["value"] == 2000 < reported
    tier3 = at(google, setup(google, tier="t1", upgrades="t3"), {}, rate)
    low, high = f["tier3_cap_low"]["value"], f["tier3_cap_high"]["value"]
    assert (low, high) == (20000, 100000)
    # DOCUMENTED GAP. The reported amount lies inside the documented Tier 3 range. With the Tier 3
    # assumption switched on, the model uses the top of the range, is not stopped, and gives the
    # reported amount. At the bottom of the range it would have stopped at US$20,000. So a capped
    # setup reproduces the figure only if (a) Tier 3's conditions, US$1,000 paid and 30 days since
    # first payment, were already met, and (b) the account's Tier 3 cap was above US$82,314.44.
    # The article states neither the account's tier, nor its age, nor its cap. The model therefore
    # cannot say that a capped setup with automatic upgrades explains this bill, and does not.
    assert low < reported <= high, ("the reported amount no longer lies inside the documented Tier 3 range; "
                                    "re-read the sources and rewrite this part of the test and METHODOLOGY.md")
    assert tier3["state"] == "not_reached" and money(tier3) == reported
    assumed = next(s for s in google["model"]["stops"] if s["id"] == "tier3_assumed")
    assert any("assumption you switched on" in c for c in assumed["caveats"])
    assert any("range" in c and "may be higher" in c for c in assumed["caveats"])

    # METHODOLOGY.md states the same results, in the same figures.
    method = (ROOT / "METHODOLOGY.md").read_text(encoding="utf-8")
    section = method.split("### Checked against a reported case", 1)[1].split("\n### ", 1)[0]
    for figure in ("$82,314.44", "$5,000", "$250", "$535.81", "$2,000", "$20,000", "about $1,714.88 an hour"):
        assert figure in section, f"METHODOLOGY.md no longer states {figure} for the Gemini case"
    assert "does not show that this is what happened" in section and "records this as a gap" in section


def test_the_gemini_rate_typed_into_the_page_gives_the_reported_amount(export):
    """The page's button types the rate to six decimal places. That must still give the reported cents."""
    incident = next(i for i in export["incidents"] if i["id"] == GEMINI)
    google = provider(export, "google")
    typed = float(incident["rate_text"])
    result = at(google, setup(google, tier="none"), {}, typed)
    assert money(result) == incident["amount_usd"]
    assert wakeup.format_usd(result["amount"]) == "US$82,314.44"


# -- What the page shows for a rate and for very small figures ---------------------------------


@pytest.mark.parametrize("typed, shown", [
    ("0.004", "US$0.004"),
    ("1.005", "US$1.005"),
    ("1714.884167", "US$1,714.884167"),
    ("1,714.884167", "US$1,714.884167"),      # typed with a thousands separator
    ("US$ 250", "US$250"),
    ("37.50", "US$37.5"),                     # trailing zeros are trimmed
    (".5", "US$0.5"),
    ("1234567.1234564", "US$1,234,567.123456"),   # past six places the last place is rounded
    ("0.0000005", "US$0.000001"),
    ("0.0000004", "less than US$0.000001"),   # never shown as zero
])
def test_a_rate_is_shown_as_typed_not_rounded_to_cents(typed, shown):
    assert wakeup.format_rate(typed) == shown


def test_a_figure_under_one_cent_is_never_shown_as_zero():
    assert wakeup.format_usd(0) == "US$0"
    for value in (0.004, 0.005, 0.0099, 0.000001):
        assert wakeup.format_usd(value) == "less than US$0.01"
    # One cent or more is rounded as before: to whole cents, half up.
    assert wakeup.format_usd(0.01) == "US$0.01"
    assert wakeup.format_usd(0.096) == "US$0.10"
    assert wakeup.format_usd(1.005) == "US$1"
    assert wakeup.format_usd(48.24) == "US$48.24"
    assert wakeup.format_usd(82314.44) == "US$82,314.44"


def test_small_rates_give_a_truthful_summary(export):
    """Typing 0.004 once showed 'US$0 an hour' and 'US$0 after 1 hour'; 1.005 showed 'US$1 an hour'."""
    openai = provider(export, "openai")
    choices = setup(openai)                                   # nothing switched on stops spend

    def shown(rate: str) -> tuple[list[str], str]:
        results = [at(openai, choices, {}, float(rate), h) for h in wakeup.WINDOWS]
        assert [r["state"] for r in results] == ["no_stop"] * 3
        return [wakeup.figure_text(r) for r in results], wakeup.summary_text(openai, rate, results)

    figures, summary = shown("0.004")
    assert figures == ["less than US$0.01", "US$0.10", "US$0.19"]
    assert summary == (f"{openai['short_name']} at US$0.004 an hour, in this setup: less than US$0.01 after 1 hour; "
                       "US$0.10 after 24 hours; US$0.19 after 48 hours.")
    assert "US$0 " not in summary

    figures, summary = shown("1.005")
    assert figures == ["US$1", "US$24.12", "US$48.24"]        # the figures are rounded as before
    assert summary.startswith(f"{openai['short_name']} at US$1.005 an hour, in this setup: US$1 after 1 hour;")

    incident = next(i for i in export["incidents"] if i["id"] == GEMINI)
    assert incident["rate_text"] == "1714.884167"
    google = provider(export, "google")
    results = [at(google, setup(google, tier="none"), {}, float(incident["rate_text"]), h) for h in wakeup.WINDOWS]
    summary = wakeup.summary_text(google, incident["rate_text"], results)
    assert summary.startswith(f"{google['short_name']} at US$1,714.884167 an hour, in this setup: ")
    assert summary.endswith("US$82,314.44 after 48 hours.")


def test_worked_examples_say_what_the_page_shows(export):
    examples = wakeup.build_examples(export)["examples"]
    assert {"0.004", "1.005"} <= {e["rate"] for e in examples}
    for e in examples:
        assert e["rate_shown"] == wakeup.format_rate(e["rate"]) and f" at {e['rate_shown']} an hour, " in e["summary"]
        for w in e["windows"]:
            if w["state"] == "needs_amount":
                assert w["shown"] == "an amount not typed yet"
                continue
            assert w["shown"] in e["summary"]
            # A rate above zero never gives a figure shown as zero.
            assert not re.match(r"US\$0( |$)", w["shown"]), f"{e['provider']} ({e['label']}) shows {w['shown']}"
    small = [w["shown"] for e in examples if e["rate"] == "0.004" for w in e["windows"] if w["hours"] == 1]
    assert small and all(s.startswith("less than US$0.01") for s in small if s != "an amount not typed yet")


# -- The same rate with nothing stopping spend --------------------------------------------------


def test_the_google_default_is_set_beside_nothing_stopping_spend(export):
    """At the Gemini incident's rate, the starting Google setup against the rate times 48 hours."""
    incident = next(i for i in export["incidents"] if i["id"] == GEMINI)
    google = provider(export, "google")
    result = at(google, setup(google), {}, float(incident["rate_text"]))
    assert result["hours"] == wakeup.COMPARE_AT == 48
    assert result["state"] == "stopped_unknown" and result["binding"] == "tier1"
    sentence = wakeup.comparison_text(result)
    assert sentence == ("With nothing stopping spend, 48 hours at this rate would be US$82,314.44. "
                        "In this setup it is US$250 plus an unknown overshoot.")
    # Both figures come from the data: the incident's reported amount and the Tier 1 cap.
    assert wakeup.format_usd(incident["amount_usd"]) == "US$82,314.44"
    assert google["figures"]["tier1_cap"]["display"] == "US$250"
    assert wakeup.format_usd(result["free"]) in sentence and wakeup.figure_text(result) in sentence


def test_no_comparison_when_nothing_stops_spend(export):
    incident = next(i for i in export["incidents"] if i["id"] == GEMINI)
    google = provider(export, "google")
    rate = float(incident["rate_text"])
    # No tier cap, Postpay, alerts only: nothing documented stops spend, so there is nothing to compare.
    result = at(google, setup(google, tier="none"), {}, rate)
    assert result["state"] == "no_stop" and wakeup.comparison_text(result) is None
    # A stop that is switched on but not reached in the window saves nothing either.
    groq = provider(export, "groq")
    result = at(groq, setup(groq, limit="on"), {"limit_amount": 400.0}, 1.0)
    assert result["state"] == "not_reached" and wakeup.comparison_text(result) is None
    # An amount that has not been typed gives no figure to compare.
    openai = provider(export, "openai")
    result = at(openai, setup(openai, hard_limit="on"), {}, 1000)
    assert result["state"] == "needs_amount" and wakeup.comparison_text(result) is None


def test_a_stop_with_a_known_lag_is_compared_without_the_word_unknown(export):
    groq = provider(export, "groq")
    result = at(groq, setup(groq, limit="on"), {"limit_amount": 400.0}, 60)
    assert result["state"] == "stopped"
    assert wakeup.comparison_text(result) == ("With nothing stopping spend, 48 hours at this rate would be US$2,880. "
                                              "In this setup it is US$415.")


def test_worked_examples_carry_the_comparison(site, export):
    """Each worked example holds the sentence, or null, for its 48-hour figure, so the browser can be checked against it."""
    examples = wakeup.build_examples(export)["examples"]
    with_sentence = 0
    for e in examples:
        p = provider(export, e["provider"])
        result = at(p, e["choices"], {k: float(v) for k, v in e["amounts"].items()}, float(e["rate"]))
        last = e["windows"][-1]
        assert last["hours"] == wakeup.COMPARE_AT
        lower = last["amount"] is not None and last["amount"] < wakeup.cents(result["free"])
        assert (e["comparison"] is not None) == lower, f"{e['provider']} ({e['label']})"
        if lower:
            with_sentence += 1
            assert e["comparison"] == wakeup.comparison_text(result)
            assert e["comparison"].startswith("With nothing stopping spend, 48 hours at this rate would be "
                                              + wakeup.format_usd(result["free"]) + ". ")
            assert e["comparison"].endswith("In this setup it is " + last["shown"] + ".")
    assert 0 < with_sentence < len(examples)
    published = json.loads((site / "data/wake-up-call-examples.json").read_text(encoding="utf-8"))["examples"]
    assert [e["comparison"] for e in published] == [e["comparison"] for e in examples]


def test_the_page_has_a_place_for_the_comparison_under_the_figures(site):
    html = (site / "wake-up-call/index.html").read_text(encoding="utf-8")
    assert html.index('id="wake-figures"') < html.index('<p id="wake-compare"') < html.index('id="wake-best"')
    script = (site / "assets/js/wake-up-call.js").read_text(encoding="utf-8")
    assert "With nothing stopping spend, " in script


def test_incident_buttons_show_the_rate_they_type(site, export):
    html = (site / "wake-up-call/index.html").read_text(encoding="utf-8")
    for inc in export["incidents"]:
        if inc["rate_text"]:
            label = f'data-rate="{inc["rate_text"]}">Use {wakeup.format_rate(inc["rate_text"])} an hour</button>'
            assert label in html
    assert ">Use US$1,714.884167 an hour</button>" in html


# -- Where a tier figure can be too low ---------------------------------------------------------


def test_google_tier_one_figure_is_called_a_floor_with_the_reported_case(export):
    google = provider(export, "google")
    choices = setup(google)
    assert choices["tier"] == "t1" and choices["upgrades"] == "none", "the assumption must stay off to begin with"
    notes = [n for n in google["model"]["notes"]
             if wakeup.matches(n["when"], choices) and n["text"].startswith("Automatic upgrades are documented")]
    assert len(notes) == 1
    note = notes[0]
    cap = google["figures"]["tier1_cap"]["display"]
    assert f"The {cap} Tier 1 figure holds only for an account that has not met the Tier 2 and Tier 3 conditions" in note["text"]
    assert "it is a floor, not a maximum" in note["text"] and f"of one developer's {cap} tier." in note["text"]
    # The reported case is in the words of the field the note cites.
    assert note["cites"] == ["automatic_limit_increases.detail"]
    field = squash(next(p for p in PROVIDERS["providers"] if p["id"] == "google")["automatic_limit_increases"]["detail"])
    quoted = re.findall(r'"([^"]+)"', note["text"])
    assert quoted == ["Google confirmed that usage driven by an attacker triggered an automatic raise"]
    assert squash(quoted[0]) in field and squash("Per The Register") in field
    # The linked incident is a real record about a Google account.
    linked = next(i for i in INCIDENTS["incidents"] if i["id"] == note["incident"])
    assert linked["provider"].startswith("Google") and "automatic upgrade" in linked["cause"]
    # The figure itself is unchanged: the Tier 1 cap plus an unknown overshoot.
    result = at(google, choices, {}, 1000)
    assert money(result) == google["figures"]["tier1_cap"]["value"] and result["unknown_overshoot"]
    # On Tier 2 the note about upgrades stays, without the Tier 1 sentence.
    tier2 = [n for n in google["model"]["notes"] if wakeup.matches(n["when"], setup(google, tier="t2"))
             and n["text"].startswith("Automatic upgrades are documented")]
    assert len(tier2) == 1 and "Tier 1 figure" not in tier2[0]["text"] and tier2[0]["incident"] is None
    # No other note links an incident that is not in the data.
    known = {i["id"] for i in INCIDENTS["incidents"]}
    assert all(n["incident"] in known for p in export["providers"] for n in p["model"]["notes"] if n["incident"])


def test_a_note_cannot_link_an_incident_that_is_not_in_the_data():
    incidents = nc_data.load_incidents(ROOT)
    linked = wakeup.MODELS["google"]["notes"]
    target = next(n["incident"] for n in linked if n["incident"])
    fewer = {**incidents, "incidents": [i for i in incidents["incidents"] if i["id"] != target]}
    with pytest.raises(nc_data.DataError, match="which is not in incidents/incidents.yaml"):
        wakeup.build_export(nc_data.load_providers(ROOT), fewer)


def test_the_reported_raise_leaving_the_data_stops_the_build(repo, tmp_path, capsys):
    path = repo / "data/providers.yaml"
    text = path.read_text(encoding="utf-8")
    assert text.count("Google confirmed that usage") == 1
    path.write_text(text.replace("Google confirmed that usage", "Google said that usage"), encoding="utf-8")
    subprocess.run([sys.executable, str(repo / "scripts/build_providers_md.py")], check=True, capture_output=True)
    assert build(repo, tmp_path / "out") == 1
    assert "which is not in the cited data" in capsys.readouterr().err


def test_the_page_and_the_method_say_where_a_tier_figure_can_be_too_low(site):
    text = page_text(site / "wake-up-call/index.html")
    assert squash("A tier figure holds only for an account that has not met the documented conditions for a higher "
                  "tier; for an account that has met them, it is a floor, not a maximum.") in squash(text)
    method = (ROOT / "METHODOLOGY.md").read_text(encoding="utf-8")
    section = method.split("\n## Wake-Up Call\n", 1)[1].split("\n## ", 1)[0]
    assert "it is a floor, not a maximum" in section
    assert "(incidents/2026-04-gemini-12k-tier-upgrade.md)" in section


# -- The page -------------------------------------------------------------------------------


def test_page_says_what_it_is_and_what_it_is_not(site):
    path = site / "wake-up-call/index.html"
    html = path.read_text(encoding="utf-8")
    text = page_text(path)
    assert "<h1>Wake-Up Call</h1>" in html
    assert "See the bill you could wake up to." in text
    assert "1 hour, 24 hours and 48 hours" in text
    assert "before anything in the provider’s documented controls actually stops spend" in text
    assert text.count(wakeup.NOTICE) >= 3
    assert "not a prediction of a real bill" in wakeup.NOTICE and "not financial advice" in wakeup.NOTICE
    assert 'href="../data/wake-up-call.json"' in html
    assert 'href="../method/#wake-up-call"' in html


def test_page_is_in_the_menu_and_linked_from_home(site):
    home = (site / "index.html").read_text(encoding="utf-8")
    assert home.count('href="wake-up-call/"') >= 2              # the menu, and the home page itself
    assert "See the bill you could wake up to." in page_text(site / "index.html")
    for page in ("checklist", "providers", "method"):
        assert '<a href="../wake-up-call/">Wake-Up Call</a>' in (site / page / "index.html").read_text(encoding="utf-8")
    assert 'aria-current="page">Wake-Up Call</a>' in (site / "wake-up-call/index.html").read_text(encoding="utf-8")


def test_page_works_without_javascript(site):
    html = (site / "wake-up-call/index.html").read_text(encoding="utf-8")
    assert 'class="wake needs-js" id="wake"' in html and "<noscript>" in html
    assert html.index("</noscript>") < html.index('id="wake"') < html.index('<table class="wake-table">')
    for script in re.findall(r"<script[^>]*>", html):
        assert "src=" in script and "defer" in script
    assert re.findall(r'<script src="([^"]+)"', html) == [
        "../assets/js/wake-up-call-data.js", "../assets/js/wake-up-call.js"]
    form = re.search(r"<form[^>]*>", html).group(0)
    assert "action" not in form and "method" not in form
    css = (site / "assets/css/site.css").read_text(encoding="utf-8")
    assert ".js .tools.needs-js, .js .wake.needs-js { display: block; }" in css


def test_static_table_matches_the_data(site, export):
    html = (site / "wake-up-call/index.html").read_text(encoding="utf-8")
    table = re.search(r'<table class="wake-table">.*?</table>', html, re.S).group(0)
    rows = re.findall(r'<tr id="wake-row-([^"]+)">(.*?)</tr>', table, re.S)
    assert [r[0] for r in rows] == [p["id"].replace("_", "-") for p in PROVIDERS["providers"]]
    unknown = 0
    for source, out, (_, row) in zip(PROVIDERS["providers"], export["providers"], rows):
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        assert len(cells) == 5, source["id"]
        cap, alerts, reload, increase, lag = cells
        assert f'<code>{source["hard_cap"]["exists"]}</code>' in cap
        assert f'<code>{source["auto_reload"]["status"]}</code>' in reload
        assert f'<code>{source["automatic_limit_increases"]["status"]}</code>' in increase
        assert f'<code>{source["enforcement_lag"]["status"]}</code>' in lag
        said = source["alert_only_budgets"]
        if isinstance(said, dict):
            assert f'<code>{said["status"]}</code>' in alerts
            said = said["detail"]
        plain = squash(__import__("html").unescape(re.sub(r"<[^>]+>", " ", alerts)))
        assert squash(" ".join(said.split())) in plain, f"{source['id']}: the alert statement is not in the table"
        assert f'datetime="{source["last_verified"]}"' in row
        assert f'href="../providers/#{source["id"].replace("_", "-")}"' in row
        figures = out["figures"].values()
        for fig in figures:
            assert f"{fig['label']}: {fig['qualified']}" in __import__("html").unescape(row), f"{source['id']}: {fig['label']}"
        if any(fig["group"] == "lag" for fig in figures):
            assert "Unknown: the data gives no figure." not in lag
        else:
            assert "Unknown: the data gives no figure." in lag, f"{source['id']}: lag must read unknown"
            unknown += 1
    assert unknown == sum(1 for p in export["providers"] if not any(f["group"] == "lag" for f in p["figures"].values()))
    assert unknown >= 9
    # AWS's lag is from reporting, and the table says so.
    aws = dict(rows)["aws-bedrock"]
    assert "(<code>reported</code>)" in aws


def test_incident_starts_are_the_incidents_with_a_reported_window(site, export):
    html = (site / "wake-up-call/index.html").read_text(encoding="utf-8")
    buttons = re.findall(r'<button type="button" class="start" data-incident="([^"]+)" data-rate="([^"]+)">', html)
    wanted = [(i["id"], i["rate_text"]) for i in export["incidents"] if i["rate_text"]]
    assert buttons == wanted and (GEMINI, "1714.884167") in buttons
    text = page_text(site / "wake-up-call/index.html")
    for inc in INCIDENTS["incidents"]:
        if any(inc["id"] == b[0] for b in buttons):
            assert squash(inc["amount"]) in squash(text)
            assert f'{inc["sources"][0]["title"]}, read {inc["sources"][0]["accessed"]}' in text


def test_methodology_explains_the_model():
    text = (ROOT / "METHODOLOGY.md").read_text(encoding="utf-8")
    section = text.split("\n## Wake-Up Call\n", 1)[1].split("\n## ", 1)[0]
    for heading in ("### Where its numbers come from", "### The arithmetic", "### Setup choices",
                    "### Checked against a reported case", "### Limits of the model"):
        assert heading in section
    assert "a model of documented controls, not a prediction of a real bill. It is not financial advice." in section
    assert "Nothing here is financial advice." in section
    assert "labelled **reported**" in section and "unknown is not treated as zero" in section


def test_changelog_gains_a_line_not_a_release():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.findall(r"^## \[(.+?)\] - (\S+)$", text, re.M) == [(PROVIDERS["dataset_version"], PROVIDERS["dataset_date"])]
    assert "- [Wake-Up Call](site/templates/wake-up-call.html)" in text

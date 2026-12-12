"""The $51 Self-Check: its rules, its export and its page.

The rules live in one place, scripts/nc_selfcheck.py. These tests check every row of the rule
tables on small made-up provider entries, then every real provider against a lookup written
out here by hand, then the page the build writes.
"""
import html as html_lib
import json
import re

import pytest
import yaml

import build_site
import nc_selfcheck as selfcheck
from conftest import ROOT, build

PROVIDERS = yaml.safe_load((ROOT / "data/providers.yaml").read_text(encoding="utf-8"))
REAL = PROVIDERS["providers"]
PAGE = "51-self-check/index.html"

CONFIRMED, AT_RISK, UNKNOWN = "confirmed", "at_risk", "unknown"
MISSING = object()


def entry(**fields) -> dict:
    """A made-up provider entry with only the fields given. MISSING leaves a field out."""
    made = {"id": "made_up", "name": "Made-up provider"}
    for path, value in fields.items():
        if value is MISSING:
            continue
        keys = path.split("__")
        node = made
        for key in keys[:-1]:
            node = node.setdefault(key, {})
        node[keys[-1]] = value
    return made


def state(provider, check, answer) -> str:
    return selfcheck.check_verdict(provider, check, answer)["state"]


# ---------------------------------------------------------------------------
# Every row of the four rule tables, on made-up entries.

CAP = lambda word: entry(hard_cap__exists=word)                       # noqa: E731
ALERTS = lambda value: entry(alert_only_budgets=value)                # noqa: E731
RELOAD = lambda word: entry(auto_reload__status=word)                 # noqa: E731
RAISE = lambda word: entry(automatic_limit_increases__status=word)    # noqa: E731
LAG = lambda word: entry(enforcement_lag__status=word)                # noqa: E731

TABLE = [
    # Check "limit"
    ("limit", "hard", CAP("yes"), "confirmed"),
    ("limit", "hard", CAP("yes_with_conditions"), "unknown"),
    ("limit", "hard", CAP("no_documented"), "unknown"),
    ("limit", "hard", CAP("unverified"), "unknown"),
    ("limit", "hard", CAP(MISSING), "unknown"),
    ("limit", "hard", CAP("a_word_not_in_the_table"), "unknown"),
    ("limit", "alert", ALERTS("Budgets only send email."), "at_risk"),
    ("limit", "alert", ALERTS({"status": "documented", "detail": "Budgets only send email."}), "at_risk"),
    ("limit", "alert", ALERTS({"status": "not_documented", "detail": "Nothing found."}), "unknown"),
    ("limit", "alert", ALERTS({"status": "unverified", "detail": "Could not confirm."}), "unknown"),
    ("limit", "alert", ALERTS(MISSING), "unknown"),
    ("limit", "alert", ALERTS({"status": "a_word_not_in_the_table", "detail": "x"}), "unknown"),
    ("limit", "none", CAP("yes"), "at_risk"),
    ("limit", "none", CAP("no_documented"), "at_risk"),
    ("limit", "none", CAP(MISSING), "at_risk"),
    ("limit", "none", ALERTS("Budgets only send email."), "at_risk"),
    ("limit", "unsure", CAP("yes"), "unknown"),
    ("limit", "unsure", ALERTS("Budgets only send email."), "unknown"),
    ("limit", "unsure", CAP(MISSING), "unknown"),
    # Check "reload"
    ("reload", "on", RELOAD("on_by_default_in_prepaid_setup"), "at_risk"),
    ("reload", "on", RELOAD("optional"), "at_risk"),
    ("reload", "on", RELOAD("optional_default_not_documented"), "at_risk"),
    ("reload", "off", RELOAD("on_by_default_in_prepaid_setup"), "confirmed"),
    ("reload", "off", RELOAD("optional"), "confirmed"),
    ("reload", "off", RELOAD("optional_default_not_documented"), "confirmed"),
    ("reload", "unsure", RELOAD("on_by_default_in_prepaid_setup"), "unknown"),
    ("reload", "unsure", RELOAD("optional"), "unknown"),
    ("reload", "unsure", RELOAD("optional_default_not_documented"), "unknown"),
    ("reload", "on", RELOAD("not_documented"), "unknown"),
    ("reload", "off", RELOAD("not_documented"), "unknown"),
    ("reload", "unsure", RELOAD("not_documented"), "unknown"),
    ("reload", "on", RELOAD("not_applicable"), "unknown"),
    ("reload", "off", RELOAD("not_applicable"), "unknown"),
    ("reload", "unsure", RELOAD("not_applicable"), "unknown"),
    ("reload", "on", RELOAD(MISSING), "unknown"),
    ("reload", "off", RELOAD(MISSING), "unknown"),
    ("reload", "on", RELOAD("a_word_not_in_the_table"), "unknown"),
    ("reload", "off", RELOAD("a_word_not_in_the_table"), "unknown"),
    # Check "increase"
    ("increase", "rises", RAISE("documented"), "at_risk"),
    ("increase", "fixed", RAISE("documented"), "unknown"),
    ("increase", "unsure", RAISE("documented"), "unknown"),
    ("increase", "rises", RAISE("partly_documented"), "unknown"),
    ("increase", "fixed", RAISE("partly_documented"), "unknown"),
    ("increase", "unsure", RAISE("partly_documented"), "unknown"),
    ("increase", "rises", RAISE("not_documented"), "unknown"),
    ("increase", "fixed", RAISE("not_documented"), "unknown"),
    ("increase", "unsure", RAISE("not_documented"), "unknown"),
    ("increase", "rises", RAISE(MISSING), "unknown"),
    ("increase", "fixed", RAISE(MISSING), "unknown"),
    ("increase", "rises", RAISE("a_word_not_in_the_table"), "unknown"),
    ("increase", "fixed", RAISE("a_word_not_in_the_table"), "unknown"),
    # Check "delay"
    ("delay", "room", LAG("documented"), "confirmed"),
    ("delay", "room", LAG("reported"), "confirmed"),
    ("delay", "nomargin", LAG("documented"), "at_risk"),
    ("delay", "nomargin", LAG("reported"), "at_risk"),
    ("delay", "unsure", LAG("documented"), "unknown"),
    ("delay", "unsure", LAG("reported"), "unknown"),
    ("delay", "room", LAG("not_documented"), "unknown"),
    ("delay", "nomargin", LAG("not_documented"), "unknown"),
    ("delay", "unsure", LAG("not_documented"), "unknown"),
    ("delay", "room", LAG("unverified"), "unknown"),
    ("delay", "nomargin", LAG("unverified"), "unknown"),
    ("delay", "room", LAG(MISSING), "unknown"),
    ("delay", "nomargin", LAG(MISSING), "unknown"),
    ("delay", "room", LAG("a_word_not_in_the_table"), "unknown"),
    ("delay", "nomargin", LAG("a_word_not_in_the_table"), "unknown"),
]


@pytest.mark.parametrize("check,answer,provider,expected", TABLE,
                         ids=[f"{c}-{a}-{n}" for n, (c, a, _, _) in enumerate(TABLE)])
def test_every_row_of_the_rule_tables(check, answer, provider, expected):
    assert state(provider, check, answer) == expected


def test_the_table_covers_every_answer_of_every_check():
    covered = {(c, a) for c, a, _, _ in TABLE}
    for check in selfcheck.CHECKS:
        for answer, _ in check["answers"]:
            assert (check["id"], answer) in covered, (check["id"], answer)


@pytest.mark.parametrize("provider", [None, {}, {"id": "x"}, "not an entry", {"hard_cap": "not a mapping"},
                                      {"auto_reload": {"status": 7}}, {"enforcement_lag": None}])
def test_a_missing_entry_or_field_gives_unknown_and_never_raises(provider):
    for check in selfcheck.CHECKS:
        for answer, _ in check["answers"]:
            got = state(provider, check["id"], answer)
            # "Nothing set" is At risk whatever the data says: it is the visitor's own answer.
            assert got == ("at_risk" if (check["id"], answer) == ("limit", "none") else "unknown")


def test_an_answer_the_check_does_not_have_is_treated_as_not_sure():
    assert selfcheck.check_verdict(CAP("yes"), "limit", "something else") == {
        "check": "limit", "answer": "unsure", "state": "unknown", "reason": "unsure"}


def test_evaluate_returns_the_four_verdicts_in_order():
    got = selfcheck.evaluate(entry(hard_cap__exists="yes", auto_reload__status="optional",
                                   automatic_limit_increases__status="documented",
                                   enforcement_lag__status="reported"),
                             {"limit": "hard", "reload": "on", "increase": "rises", "delay": "room"})
    assert [v["check"] for v in got] == ["limit", "reload", "increase", "delay"]
    assert [v["state"] for v in got] == ["confirmed", "at_risk", "at_risk", "confirmed"]
    defaults = selfcheck.evaluate(REAL[0])
    assert [v["answer"] for v in defaults] == ["unsure"] * 4
    assert [v["state"] for v in defaults] == ["unknown"] * 4


def test_reasons_say_what_the_rules_require():
    reasons = selfcheck.REASONS
    reason = lambda p, c, a: reasons[selfcheck.check_verdict(p, c, a)["reason"]]   # noqa: E731
    none = reason(CAP("yes"), "limit", "none")
    assert "not set a limit of your own" in none and "including any default, is quoted below" in none
    assert reason(RELOAD("optional"), "reload", "on") == (
        "Auto-reload refills credit when the balance is low, so a refilled balance is not a spending limit.")
    assert "The data records this as not applicable for this provider." in reason(RELOAD("not_applicable"), "reload", "on")
    not_documented = "Not documented means we found no statement, not that it does not happen."
    for answer in ("rises", "fixed", "unsure"):
        assert not_documented in reason(RAISE("not_documented"), "increase", answer)
    for answer in ("room", "nomargin", "unsure"):
        text = reason(LAG("reported"), "delay", answer)
        assert "reported" in text and "news reporting, not the provider's own pages" in text
        assert "news reporting" not in reason(LAG("documented"), "delay", answer)


def test_no_rule_gives_confirmed_for_automatic_increases():
    for word in ("documented", "partly_documented", "not_documented", MISSING, "other"):
        for answer in ("rises", "fixed", "unsure"):
            assert state(RAISE(word), "increase", answer) != "confirmed"


# ---------------------------------------------------------------------------
# Every real provider, against a lookup written out separately from the module's rules.

def expected_state(p: dict, check: str, answer: str) -> str:
    """Section 1.2 of the rules, read plainly from the provider's status words."""
    if check == "limit":
        if answer == "none":
            return "at_risk"
        if answer == "hard":
            return "confirmed" if p["hard_cap"]["exists"] == "yes" else "unknown"
        if answer == "alert":
            alerts = p["alert_only_budgets"]
            if isinstance(alerts, str):
                return "at_risk"
            return "at_risk" if alerts.get("status") == "documented" else "unknown"
        return "unknown"
    if check == "reload":
        if p["auto_reload"]["status"] not in ("on_by_default_in_prepaid_setup", "optional",
                                              "optional_default_not_documented"):
            return "unknown"
        return {"on": "at_risk", "off": "confirmed"}.get(answer, "unknown")
    if check == "increase":
        if p["automatic_limit_increases"]["status"] == "documented" and answer == "rises":
            return "at_risk"
        return "unknown"
    if check == "delay":
        if p["enforcement_lag"]["status"] not in ("documented", "reported"):
            return "unknown"
        return {"room": "confirmed", "nomargin": "at_risk"}.get(answer, "unknown")
    raise AssertionError(check)


ANSWERS = {"limit": ("hard", "alert", "none", "unsure"), "reload": ("on", "off", "unsure"),
           "increase": ("rises", "fixed", "unsure"), "delay": ("room", "nomargin", "unsure")}


def test_the_answers_are_the_ones_listed_here():
    assert {c["id"]: tuple(a for a, _ in c["answers"]) for c in selfcheck.CHECKS} == ANSWERS


@pytest.mark.parametrize("p", REAL, ids=lambda p: p["id"])
def test_every_real_provider_and_answer_gets_the_state_the_rules_give(p):
    export = {e["id"]: e for e in selfcheck.build_export(PROVIDERS)["providers"]}[p["id"]]
    for check, answers in ANSWERS.items():
        for answer in answers:
            want = expected_state(p, check, answer)
            assert state(p, check, answer) == want, (p["id"], check, answer)
            assert export["checks"][check]["verdicts"][answer]["state"] == want, (p["id"], check, answer)


def test_no_data_gives_unknown():
    cases = [
        ("limit", ("alert",), ALERTS({"status": "not_documented", "detail": "x"})),
        ("reload", ("on", "off", "unsure"), RELOAD("not_documented")),
        ("reload", ("on", "off", "unsure"), RELOAD("not_applicable")),
        ("increase", ("rises", "fixed", "unsure"), RAISE("not_documented")),
        ("delay", ("room", "nomargin", "unsure"), LAG("not_documented")),
        ("limit", ("hard",), CAP("no_documented")),
    ]
    for check, answers, provider in cases:
        for answer in answers:
            assert state(provider, check, answer) == "unknown", (check, answer)
    # The same holds for the real providers whose data records these gaps.
    for p in REAL:
        if p["hard_cap"]["exists"] == "no_documented":
            assert state(p, "limit", "hard") == "unknown"
        if p["enforcement_lag"]["status"] == "not_documented":
            assert {state(p, "delay", a) for a in ANSWERS["delay"]} == {"unknown"}
        if p["auto_reload"]["status"] in ("not_documented", "not_applicable"):
            assert {state(p, "reload", a) for a in ANSWERS["reload"]} == {"unknown"}
        if p["automatic_limit_increases"]["status"] == "not_documented":
            assert {state(p, "increase", a) for a in ANSWERS["increase"]} == {"unknown"}


# ---------------------------------------------------------------------------
# The export the page reads: quoted text, dates and sources.

def collapse(text) -> str:
    return " ".join(str(text).split())


def data_text(p: dict, check: str) -> list[str]:
    if check == "limit":
        alerts = p["alert_only_budgets"]
        texts = [p["hard_cap"]["behavior"], p["hard_cap"].get("conditions"),
                 alerts if isinstance(alerts, str) else alerts.get("detail")]
    else:
        field = {"reload": "auto_reload", "increase": "automatic_limit_increases", "delay": "enforcement_lag"}[check]
        texts = [p[field]["detail"]]
    return [collapse(t) for t in texts if t]


@pytest.mark.parametrize("p", REAL, ids=lambda p: p["id"])
def test_the_export_quotes_the_data_word_for_word_with_dates_and_sources(p):
    export = {e["id"]: e for e in selfcheck.build_export(PROVIDERS)["providers"]}[p["id"]]
    assert export["name"] == p["name"]
    assert export["last_verified"] == str(p["last_verified"])
    assert [s["url"] for s in export["sources"]] == [s["url"] for s in p["sources"]]
    assert [s["title"] for s in export["sources"]] == [s["title"] for s in p["sources"]]
    for s, got in zip(p["sources"], export["sources"]):
        assert got["accessed"] == str(s.get("accessed", p["last_verified"]))
    assert export["verify_by_hand"] == [collapse(line) for line in p["verify_by_hand"]]
    for check, answers in ANSWERS.items():
        info = export["checks"][check]
        assert [q["text"] for q in info["quotes"]] == data_text(p, check)
        for answer in answers:
            verdict = info["verdicts"][answer]
            assert verdict["state"] in ("confirmed", "at_risk", "unknown")
            assert verdict["reason"] in selfcheck.REASONS


def test_steps_and_checks_in_the_export():
    export = selfcheck.build_export(PROVIDERS)
    assert [c["id"] for c in export["checks"]] == list(ANSWERS)
    for c in export["checks"]:
        assert c["default"] == c["answers"][-1]["id"] == "unsure"
        assert c["steps"] and all(s in export["steps"] for s in c["steps"])
        assert "layers" in c["steps"] and "by_hand" in c["steps"]
    assert export["states"] == {k: dict(v) for k, v in selfcheck.STATES.items()}


# ---------------------------------------------------------------------------
# Wording: fixed sentences, and the words the page must not use.

def provider_names() -> list[str]:
    names = set()
    for p in REAL:
        names.add(p["name"])
        names.add(p["name"].split(" (")[0])
    return sorted(names, key=len, reverse=True)


def test_reasons_and_steps_hold_no_digit_dollar_provider_name_or_date():
    texts = list(selfcheck.REASONS.values()) + list(selfcheck.STEPS.values()) + [selfcheck.CONFIRMED_NOTE]
    words = set()
    for p in REAL:
        words.update(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z.-]+", p["name"]) if len(w) > 3)
    words -= {"console", "cloud", "platform", "agent", "admin", "panel"}   # ordinary words inside names
    for text in texts:
        assert not re.search(r"\d", text), text
        assert "$" not in text, text
        assert not re.search(r"\b(january|february|march|april|may|june|july|august|september|october|"
                             r"november|december)\b", text, re.I), text
        for name in provider_names():
            assert name.lower() not in text.lower(), (name, text)
        found = {w for w in re.findall(r"[a-z][a-z.-]+", text.lower())} & words
        assert not found, (found, text)


def main_text(site) -> str:
    raw = (site / PAGE).read_text(encoding="utf-8")
    main = re.search(r"<main\b.*?</main>", raw, re.S).group(0)
    main = re.sub(r"<(script|style)\b.*?</\1>", " ", main, flags=re.S)
    return " ".join(html_lib.unescape(re.sub(r"<[^>]+>", " ", main)).split())


def own_words(site) -> str:
    """The page's own words: <main> without the provider names the data file supplies."""
    text = main_text(site)
    for name in provider_names():
        text = text.replace(name, " ")
    return text


# Terms the page and the constants must not use. Each is written backwards, so that this file does not
# itself hold the words it looks for; the trademark sign is written as an escape.
_BACKWARDS = [
    'allizom',
    'b\\?stnargb\\',
    'wollef',
    'etag?.hcnual',
    'hcnual-erp',
    ')weiver|ia(?-ssorc',
    'tartsehcro',
    'iretirc ecnatpecca',
    'b\\dekcolb\\',
    'b\\feirbb\\',
    'edualc',
    'xedoc',
    'yb-derohtua-oc',
    'yb detareneg',
    'noisses-edualc',
]
FORBIDDEN = re.compile("|".join([t[::-1] for t in _BACKWARDS] + ["\u2122", r"\bdeadline\b", r"\bsoon\b"]), re.I)
NO_RATINGS = re.compile(r"\bscore\b|\bgrade\b|\brank\b|\boverall\b|\btotal\b|\bout of\b|%", re.I)
NO_PROMISES = re.compile(r"\bguarantee\b|\bguaranteed\b|\bsafe\b|\bsecure\b|\bfully protected\b|"
                         r"\byou are protected\b|\bverified your account\b", re.I)


@pytest.mark.parametrize("pattern", [FORBIDDEN, NO_RATINGS, NO_PROMISES], ids=["terms", "ratings", "promises"])
def test_the_page_and_the_constants_avoid_these_words(site, pattern):
    for text in [own_words(site), *selfcheck.constant_texts()]:
        hit = pattern.search(text)
        assert not hit, f"{hit.group(0)!r} in: {text[max(0, hit.start() - 60):hit.end() + 60]}"


def test_the_notices_and_state_meanings_are_on_the_page_word_for_word(site):
    raw = (site / PAGE).read_text(encoding="utf-8")
    text = main_text(site)
    notice = ("This is a self-check of your settings against published documentation. It is not a verified test "
              "of how the provider behaves with real charges. Nothing here was run against any provider's systems.")
    assert selfcheck.NOTICE == notice
    assert text.count(notice) == 2
    assert "Independent tests of real provider behavior are planned. No date is promised." in text
    for meaning in (
        "Your answer matches a protection the documentation describes. We have not looked at your account.",
        "Your answer describes a setup that, according to the documentation, does not stop spending at a limit you chose.",
        "The documentation we have does not let us say, or you answered that you are not sure. "
        "Not documented does not mean the provider lacks the feature.",
    ):
        assert meaning in text
    assert [s["label"] for s in selfcheck.STATES.values()] == ["Confirmed", "At risk", "Unknown or not verifiable"]
    notes = [m.start() for m in re.finditer(r'<p class="notice self-notice" role="note">', raw)]
    assert len(notes) == 2
    assert notes[0] < raw.index('<form id="self-form"') < notes[1]
    assert notes[1] > raw.index('<section id="self-results"')
    assert "Never paste a key, password or card number anywhere. This page never asks for one." in text
    assert "Everything is worked out in your browser. Nothing you choose is sent anywhere or saved." in text


# ---------------------------------------------------------------------------
# The page.

def test_the_page_is_built_and_listed(site):
    raw = (site / PAGE).read_text(encoding="utf-8")
    assert re.findall(r"<h1>(.*?)</h1>", raw) == ["$51 Self-Check"]
    assert "<title>$51 Self-Check | NightCapster</title>" in raw
    assert f"{selfcheck.LIMIT}" == "50" and f"{selfcheck.OVER}" == "51"
    assert selfcheck.QUESTION == "If my AI spending limit is $50, what happens when I try to spend $51?"
    assert '<p class="tagline">If my AI spending limit is $50, what happens when I try to spend $51?</p>' in raw
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert "<loc>https://nightcapster.org/51-self-check/</loc>" in sitemap


def test_no_template_holds_the_amounts():
    for path in sorted((ROOT / "site/templates").glob("*.html")):
        text = path.read_text(encoding="utf-8")
        assert "$50" not in text and "$51" not in text, path.name


def test_the_home_page_links_it_inside_the_wake_up_call_band_and_the_header_is_unchanged(site):
    raw = (site / "index.html").read_text(encoding="utf-8")
    band = re.search(r'<section class="band home-wake".*?</section>', raw, re.S).group(0)
    wake = band.index('href="wake-up-call/"')
    link = band.index('href="51-self-check/"')
    assert wake < link
    assert ">Open the $51 Self-Check</a>" in band
    assert build_site.NAV == [
        ("checklist/", "Checklist"), ("wake-up-call/", "Wake-Up Call"), ("providers/", "Provider facts"),
        ("incidents/", "Incidents"), ("changes/", "What changed"), ("method/", "Method"),
        ("corrections/", "Corrections"),
    ]
    header = re.search(r"<header.*?</header>", raw, re.S).group(0)
    assert "self-check" not in header


def test_the_provider_select_lists_every_provider_in_file_order(site):
    raw = (site / PAGE).read_text(encoding="utf-8")
    select = re.search(r'<select id="self-provider".*?</select>', raw, re.S).group(0)
    options = re.findall(r'<option value="([^"]*)">(.*?)</option>', select)
    assert options[0] == ("", "Choose a provider")
    assert [(v, html_lib.unescape(t)) for v, t in options[1:]] == [(p["id"], p["name"]) for p in REAL]


def test_the_form_asks_the_four_questions_with_native_controls_only(site):
    raw = (site / PAGE).read_text(encoding="utf-8")
    form = re.search(r'<form id="self-form".*?</form>', raw, re.S).group(0)
    assert re.match(r'<form id="self-form" class="self-form" novalidate>', form)
    for check in selfcheck.CHECKS:
        fieldset = re.search(rf'<fieldset class="choice self-check" id="self-check-{check["id"]}">.*?</fieldset>',
                             form, re.S).group(0)
        assert f"<legend>{html_lib.escape(check['question'], quote=False)}</legend>" in fieldset
        radios = re.findall(r'<input type="radio" name="self-(\w+)" id="self-(\w+)-(\w+)" value="(\w+)"( checked)?>',
                            fieldset)
        assert [(r[3], bool(r[4])) for r in radios] == [(a, a == "unsure") for a, _ in check["answers"]]
        labels = {k: html_lib.unescape(v) for k, v in re.findall(r'<label for="([^"]+)">(.*?)</label>', fieldset)}
        assert labels == {f'self-{check["id"]}-{answer}': label for answer, label in check["answers"]}
    page = raw
    assert "<textarea" not in page
    for kind in re.findall(r'<input type="([^"]+)"', page):
        assert kind == "radio", kind
    assert '<label for="self-provider">Provider</label>' in form
    assert '<button type="submit" class="primary">Show my self-check</button>' in form
    assert len(re.findall(r"<form\b", page)) == 1


def test_the_page_without_javascript_explains_every_check_and_lists_every_provider(site):
    raw = (site / PAGE).read_text(encoding="utf-8")
    text = main_text(site)
    assert '<div class="self needs-js" id="self"' in raw and "<noscript>" in raw
    for check in selfcheck.CHECKS:
        assert check["about"] in text
        for outcome in check["outcomes"].values():
            assert outcome in text
    rows = re.findall(r"<tr>\s*<th scope=\"row\">(.*?)</tr>", raw, re.S)
    assert len(rows) == len(REAL)
    for p, row in zip(REAL, rows):
        assert f'href="../providers/#{p["id"].replace("_", "-")}"' in row
        assert f'<time datetime="{p["last_verified"]}">' in row
        for word in (p["hard_cap"]["exists"], p["auto_reload"]["status"],
                     p["automatic_limit_increases"]["status"], p["enforcement_lag"]["status"]):
            assert f"<code>{word}</code>" in row
    assert 'href="../checklist/"' in raw
    assert 'href="../method/#the-51-self-check"' in raw


def test_the_method_page_has_the_section_the_page_links_to(site):
    method = (site / "method/index.html").read_text(encoding="utf-8")
    assert 'id="the-51-self-check"' in method


def test_the_build_stops_without_the_method_section(repo, tmp_path):
    path = repo / "METHODOLOGY.md"
    path.write_text(path.read_text(encoding="utf-8").replace("## The $51 Self-Check", "## Something else"),
                    encoding="utf-8")
    assert build(repo, tmp_path / "out") != 0


def test_the_data_script_holds_the_export(site):
    text = (site / "assets/js/self-check-data.js").read_text(encoding="utf-8")
    m = re.fullmatch(r"(?:// .*\n)+window\.NIGHTCAPSTER_SELF_CHECK = (\{.*\});\n", text, re.S)
    assert m
    assert json.loads(m.group(1)) == json.loads(json.dumps(selfcheck.build_export(PROVIDERS)))
    assert not (site / "data/self-check.json").exists()


def test_the_page_script_stores_nothing_and_reads_nothing_from_the_address(site):
    for path in (ROOT / "site/static/js/self-check.js", site / "assets/js/self-check.js",
                 site / "assets/js/self-check-data.js"):
        text = path.read_text(encoding="utf-8")
        for word in ("localStorage", "sessionStorage", "indexedDB", "document.cookie", "location.search",
                     "location.hash", "history.pushState", "history.replaceState"):
            assert word not in text, f"{path.name} uses {word}"

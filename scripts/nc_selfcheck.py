"""$51 Self-Check: compare a visitor's own settings with what the data file records.

The question the page is built around: if my AI spending limit is $50, what happens when I
try to spend $51? The visitor picks a provider and answers four questions about their own
settings. Each check ends in one of three states: Confirmed, At risk, or Unknown or not
verifiable.

What this module does:

1. Holds the four checks: their questions, answers and defaults.
2. Holds the only copy of the verdict rules (check_verdict, evaluate). Each rule reads only
   the status words of the data fields it names. A missing field, a missing entry or a status
   word the rules do not list gives Unknown. Nothing here raises on missing data.
3. Holds the fixed sentences the page shows (reasons and steps). They name no provider and
   hold no figures and no dates. Everything about a provider comes from quoting the data.
4. Builds the export the page reads (build_export): for each provider, the quoted texts,
   sources, dates and checking steps, and the verdict for every answer of every check,
   worked out here at build time. The browser script only looks verdicts up.

What it does not do: it tests nothing, signs in to nothing and calls no provider. It is a
self-check of answers against published documentation, not a test of how a provider behaves.

Reads local files only. Licensed MIT (see LICENSES/MIT.txt).
"""

from __future__ import annotations

import nc_data as data

LIMIT = 50     # the spending limit in the page's question, in US dollars
OVER = 51      # the spend that tries to go past it

TITLE = f"${OVER} Self-Check"
QUESTION = f"If my AI spending limit is ${LIMIT}, what happens when I try to spend ${OVER}?"
PATH = f"{OVER}-self-check/"
METHOD_SECTION = f"The {TITLE}"   # its heading in METHODOLOGY.md; an id may not start with a digit

NOTICE = ("This is a self-check of your settings against published documentation. "
          "It is not a verified test of how the provider behaves with real charges. "
          "Nothing here was run against any provider's systems.")
PLANNED = "Independent tests of real provider behavior are planned. No date is promised."
PRIVACY = "Everything is worked out in your browser. Nothing you choose is sent anywhere or saved."
NO_SECRETS = "Never paste a key, password or card number anywhere. This page never asks for one."
CURRENCY_NOTE = (f"Amounts are in US dollars. If your account bills in another currency, read ${LIMIT} as your own "
                f"limit and ${OVER} as just over it. Our facts come from each provider's English-language docs "
                "and may not cover regional differences.")
SOURCES_NOTE = ("The data file does not record which page supports which field, "
                "so every source of the entry is listed.")

CONFIRMED, AT_RISK, UNKNOWN = "confirmed", "at_risk", "unknown"
STATES = {
    CONFIRMED: {
        "label": "Confirmed",
        "meaning": "Your answer matches a protection the documentation describes. "
                   "We have not looked at your account.",
    },
    AT_RISK: {
        "label": "At risk",
        "meaning": "Your answer describes a setup that, according to the documentation, "
                   "does not stop spending at a limit you chose.",
    },
    UNKNOWN: {
        "label": "Unknown or not verifiable",
        "meaning": "The documentation we have does not let us say, or you answered that you are not sure. "
                   "Not documented does not mean the provider lacks the feature.",
    },
}

UNSURE = "unsure"

# The four checks. The last answer of each is the one selected to begin with.
CHECKS = (
    {
        "id": "limit",
        "name": "Spending limit",
        "question": "What spending protection have you set on this account?",
        "answers": (
            ("hard", "A hard spending limit that blocks requests when it is reached"),
            ("alert", "A budget or alert that only sends me a notification"),
            ("none", "Nothing set"),
            (UNSURE, "I'm not sure"),
        ),
        "fields": ("hard_cap.exists", "alert_only_budgets"),
        "steps": ("hard", "alert", "by_hand", "layers"),
        "about": "Asks what protection you have set: a hard limit, an alert, or nothing. "
                 "It reads whether the data file records a hard cap, and whether it records budgets "
                 "that only alert.",
        "outcomes": {
            CONFIRMED: "You set a hard limit, and the data file records a hard cap without conditions.",
            AT_RISK: "You set nothing, or only an alert, and the data file records that alerts only notify.",
            UNKNOWN: "The data file records conditions on the hard cap, no documented hard cap, "
                     "or nothing about alerts, or you are not sure.",
        },
    },
    {
        "id": "reload",
        "name": "Auto-reload",
        "question": "Is automatic recharge or top-up (auto-reload) switched on?",
        "answers": (
            ("on", "Yes, it is on"),
            ("off", "No, it is off"),
            (UNSURE, "I'm not sure"),
        ),
        "fields": ("auto_reload.status",),
        "steps": ("reload", "by_hand", "layers"),
        "about": "Asks whether auto-reload is switched on. It reads how the data file records "
                 "auto-reload for the provider.",
        "outcomes": {
            CONFIRMED: "You switched auto-reload off, and the data file records it as a documented setting.",
            AT_RISK: "You switched auto-reload on. A refilled balance is not a spending limit.",
            UNKNOWN: "The data file records auto-reload as not documented or not applicable, "
                     "or you are not sure.",
        },
    },
    {
        "id": "increase",
        "name": "Automatic increases",
        "question": "Can your limit or usage tier rise by itself as you spend or pay more?",
        "answers": (
            ("rises", "Yes, it can rise automatically"),
            ("fixed", "No, only I can change it"),
            (UNSURE, "I'm not sure"),
        ),
        "fields": ("automatic_limit_increases.status",),
        "steps": ("increase", "by_hand", "layers"),
        "about": "Asks whether your limit or tier can rise by itself. It reads whether the data file "
                 "records automatic limit or tier increases.",
        "outcomes": {
            CONFIRMED: "This check never gives Confirmed: the documentation cannot show that "
                       "your own limit will not rise.",
            AT_RISK: "You answered that your limit can rise, and the data file records automatic increases "
                     "as documented.",
            UNKNOWN: "Any other answer, or the data file records increases as partly documented "
                     "or not documented.",
        },
    },
    {
        "id": "delay",
        "name": "Room for a delay",
        "question": "Is the limit you rely on set below the most you could afford to lose, "
                    "to leave room for a delay?",
        "answers": (
            ("room", "Yes, I left room"),
            ("nomargin", "No, it is the most I could afford to lose"),
            (UNSURE, "I'm not sure"),
        ),
        "fields": ("enforcement_lag.status",),
        "steps": ("room", "by_hand", "layers"),
        "about": "Asks whether you left room below the most you could afford to lose. It reads whether "
                 "the data file records a delay or overshoot before a limit stops spending.",
        "outcomes": {
            CONFIRMED: "You left room, and the data file records a delay or overshoot, "
                       "from the provider's pages or from news reporting.",
            AT_RISK: "You left no room, and the data file records a delay or overshoot.",
            UNKNOWN: "The data file records no delay statement or marks it unverified, or you are not sure.",
        },
    },
)
CHECK_IDS = tuple(c["id"] for c in CHECKS)
BY_ID = {c["id"]: c for c in CHECKS}

NOT_DOCUMENTED_MEANS = "Not documented means we found no statement, not that it does not happen."

# The fixed sentences behind each verdict. Chosen by check, answer and status word.
REASONS = {
    "unsure": "You answered that you are not sure. Check the setting by hand using the list below, "
              "then answer again.",
    "limit_hard_yes": "You set a hard limit, and the data file records that this provider's documentation "
                      "describes a hard cap without conditions. What it says is quoted below.",
    "limit_hard_conditions": "You set a hard limit, and the data file records conditions on this provider's "
                             "hard cap. Whether your limit blocks requests depends on those conditions, "
                             "quoted below.",
    "limit_hard_no_documented": "You set a hard limit, but the data file records no documented hard cap for "
                                "this provider. " + NOT_DOCUMENTED_MEANS,
    "limit_hard_unverified": "You set a hard limit, but the data file marks this provider's hard cap as "
                             "unverified, so we cannot say whether it blocks requests.",
    "limit_hard_missing": "The data file has no hard cap status we can read for this provider, "
                          "so we cannot say.",
    "limit_alert_documented": "An alert only sends a notification. The data file records that this "
                              "provider's documentation describes budgets that only alert, so an alert "
                              "does not stop spending at a limit you chose.",
    "limit_alert_not_documented": "The data file does not record what this provider's documentation says "
                                  "about budgets that only alert, so we cannot match your answer to it. "
                                  + NOT_DOCUMENTED_MEANS,
    "limit_alert_missing": "The data file has no statement we can read about budgets that only alert "
                           "for this provider, so we cannot say.",
    "limit_none": "You have not set a limit of your own. What the data records about this provider's limits, "
                  "including any default, is quoted below.",
    "reload_on": "Auto-reload refills credit when the balance is low, so a refilled balance is not a "
                 "spending limit.",
    "reload_off": "You answered that auto-reload is off, and the data file records auto-reload as a "
                  "documented setting for this provider. What it says is quoted below.",
    "reload_not_applicable": "The data records this as not applicable for this provider. "
                             "What it says is quoted below.",
    "reload_not_documented": "The data file records auto-reload as not documented for this provider. "
                             + NOT_DOCUMENTED_MEANS,
    "reload_missing": "The data file has no auto-reload status we can read for this provider, "
                      "so we cannot say.",
    "increase_rises": "You answered that your limit can rise by itself, and the data file records "
                      "automatic limit or tier increases as documented for this provider. "
                      "A limit that rises by itself is not one you chose.",
    "increase_fixed": "You answered that only you can change your limit, but the data file records "
                      "automatic limit or tier increases as documented for this provider, so we cannot "
                      "confirm your answer from the documentation.",
    "increase_partly": "The data file records automatic limit or tier increases as only partly documented "
                       "for this provider, so we cannot say.",
    "increase_not_documented": "The data file records automatic limit or tier increases as not documented "
                               "for this provider. " + NOT_DOCUMENTED_MEANS,
    "increase_missing": "The data file has no status we can read for automatic increases for this provider, "
                        "so we cannot say.",
    "delay_room_documented": "You left room below the most you could afford to lose, and the data file "
                             "records a delay or overshoot from this provider's own pages, quoted below.",
    "delay_room_reported": "You left room below the most you could afford to lose. The data file marks "
                           "this provider's delay as reported: the delay figure comes from news reporting, "
                           "not the provider's own pages. It is quoted below.",
    "delay_nomargin_documented": "The data file records a delay or overshoot from this provider's own pages, "
                                 "quoted below. A limit set at the most you could afford to lose leaves no "
                                 "room for it.",
    "delay_nomargin_reported": "The data file marks this provider's delay as reported: the delay figure comes "
                               "from news reporting, not the provider's own pages. It is quoted below. "
                               "A limit set at the most you could afford to lose leaves no room for it.",
    "delay_unsure_reported": "You answered that you are not sure. The data file marks this provider's delay "
                             "as reported: the delay figure comes from news reporting, not the provider's "
                             "own pages.",
    "delay_not_documented": "The data file records no delay statement for this provider. "
                            + NOT_DOCUMENTED_MEANS,
    "delay_unverified": "The data file marks this provider's delay as unverified, so we cannot say.",
    "delay_missing": "The data file has no delay status we can read for this provider, so we cannot say.",
}

STEPS = {
    "hard": "If the data above shows the provider has a hard cap, switch it on at an amount you could "
            "afford to lose.",
    "alert": "Keep alerts as a backup only. An alert sends a notification; it does not stop spending.",
    "reload": "If the data above shows auto-reload is a setting, switch it off, or set the lowest monthly "
              "ceiling the provider allows if the data above shows one.",
    "increase": "Write down your limit or tier today, and check it again after you spend or pay more.",
    "room": "Set the limit you rely on below the most you could afford to lose, to leave room for a delay.",
    "by_hand": "Check the setting by hand, using the list under “Where to check these settings by hand”.",
    "layers": "Use more than one layer of protection. The checklist lists them.",
}
CONFIRMED_NOTE = ("Nothing needs changing on the basis of this answer. Check the setting again after any "
                  "change to your account.")

# Status words, as data/providers.yaml writes them.
RELOAD_SETTING = ("on_by_default_in_prepaid_setup", "optional", "optional_default_not_documented")
LAG_KNOWN = ("documented", "reported")


# ---------------------------------------------------------------------------
# Reading the data without guessing


def _field(provider, path: str):
    """The value at a dotted path in a provider entry, or None when any part is missing."""
    value = provider
    for key in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _status(provider, path: str):
    value = _field(provider, path)
    return value if isinstance(value, str) else None


def alerts_status(provider):
    """'documented' when the data records alert-only budgets, else the mapping's status, or None.

    alert_only_budgets is either a plain string (the provider documents alert-only budgets) or
    a mapping with a status word and a detail.
    """
    value = _field(provider, "alert_only_budgets")
    if isinstance(value, str) and value.strip():
        return "documented"
    if isinstance(value, dict) and isinstance(value.get("status"), str):
        return value["status"]
    return None


# ---------------------------------------------------------------------------
# The rules: one copy, here.


def _limit(provider, answer):
    if answer == "none":
        return AT_RISK, "limit_none"
    if answer == "hard":
        exists = _status(provider, "hard_cap.exists")
        if exists == "yes":
            return CONFIRMED, "limit_hard_yes"
        return UNKNOWN, {
            "yes_with_conditions": "limit_hard_conditions",
            "no_documented": "limit_hard_no_documented",
            "unverified": "limit_hard_unverified",
        }.get(exists, "limit_hard_missing")
    if answer == "alert":
        status = alerts_status(provider)
        if status == "documented":
            return AT_RISK, "limit_alert_documented"
        if status in ("not_documented", "unverified"):
            return UNKNOWN, "limit_alert_not_documented"
        return UNKNOWN, "limit_alert_missing"
    return UNKNOWN, "unsure"


def _reload(provider, answer):
    status = _status(provider, "auto_reload.status")
    if status in RELOAD_SETTING:
        if answer == "on":
            return AT_RISK, "reload_on"
        if answer == "off":
            return CONFIRMED, "reload_off"
        return UNKNOWN, "unsure"
    return UNKNOWN, {
        "not_applicable": "reload_not_applicable",
        "not_documented": "reload_not_documented",
    }.get(status, "reload_missing")


def _increase(provider, answer):
    status = _status(provider, "automatic_limit_increases.status")
    if status == "documented":
        if answer == "rises":
            return AT_RISK, "increase_rises"
        if answer == "fixed":
            return UNKNOWN, "increase_fixed"
        return UNKNOWN, "unsure"
    return UNKNOWN, {
        "partly_documented": "increase_partly",
        "not_documented": "increase_not_documented",
    }.get(status, "increase_missing")


def _delay(provider, answer):
    status = _status(provider, "enforcement_lag.status")
    if status in LAG_KNOWN:
        if answer == "room":
            return CONFIRMED, f"delay_room_{status}"
        if answer == "nomargin":
            return AT_RISK, f"delay_nomargin_{status}"
        return UNKNOWN, "delay_unsure_reported" if status == "reported" else "unsure"
    return UNKNOWN, {
        "not_documented": "delay_not_documented",
        "unverified": "delay_unverified",
    }.get(status, "delay_missing")


RULES = {"limit": _limit, "reload": _reload, "increase": _increase, "delay": _delay}


def check_verdict(provider, check_id: str, answer: str) -> dict:
    """The verdict for one check: {'check', 'answer', 'state', 'reason'}.

    provider may be None or an entry with fields missing; that gives Unknown, never an error.
    An answer that is not one of the check's answers is treated as "not sure".
    """
    check = BY_ID[check_id]
    if answer not in {a for a, _ in check["answers"]}:
        answer = UNSURE
    state, reason = RULES[check_id](provider if isinstance(provider, dict) else None, answer)
    return {"check": check_id, "answer": answer, "state": state, "reason": reason}


def evaluate(provider, answers: dict | None = None) -> list[dict]:
    """The four verdicts, in check order. A check with no answer uses its default (not sure)."""
    answers = answers or {}
    return [check_verdict(provider, c["id"], answers.get(c["id"], default_answer(c))) for c in CHECKS]


def default_answer(check: dict) -> str:
    return check["answers"][-1][0]


# ---------------------------------------------------------------------------
# What the page shows


def one_line(text) -> str:
    """Line breaks and runs of spaces collapsed, the way the provider page shows a field."""
    return " ".join(str(text).split())


def quotes(provider: dict, check_id: str) -> list[dict]:
    """The data file's own words for one check, word for word: [{'field', 'text'}].

    A field the entry does not have is left out; nothing is written in its place.
    """
    wanted = {
        "limit": ("hard_cap.behavior", "hard_cap.conditions", "alert_only_budgets"),
        "reload": ("auto_reload.detail",),
        "increase": ("automatic_limit_increases.detail",),
        "delay": ("enforcement_lag.detail",),
    }[check_id]
    found = []
    for path in wanted:
        value = _field(provider, path)
        if path == "alert_only_budgets" and isinstance(value, dict):
            path, value = "alert_only_budgets.detail", value.get("detail")
        if isinstance(value, str) and value.strip():
            found.append({"field": path, "text": one_line(value)})
    return found


def statuses(provider: dict, check_id: str) -> list[dict]:
    """The status words a check reads, as the data file writes them: [{'field', 'word'}]."""
    out = []
    for path in BY_ID[check_id]["fields"]:
        if path == "alert_only_budgets":
            value = _field(provider, path)
            word = value.get("status") if isinstance(value, dict) else None
            if word:
                out.append({"field": "alert_only_budgets.status", "word": word})
            continue
        word = _status(provider, path)
        if word:
            out.append({"field": path, "word": word})
    return out


def provider_export(provider: dict) -> dict:
    pid = provider["id"]
    last_verified = data.parse_date(provider["last_verified"], f"{pid} last_verified")
    return {
        "id": pid,
        "name": provider["name"],
        "anchor": pid.replace("_", "-"),
        "last_verified": last_verified.isoformat(),
        "sources": [{"title": s["title"], "url": s["url"],
                     "accessed": data.source_accessed(s, provider["last_verified"], pid).isoformat()}
                    for s in provider["sources"]],
        "verify_by_hand": [one_line(line) for line in provider.get("verify_by_hand") or []],
        "checks": {
            c["id"]: {
                "statuses": statuses(provider, c["id"]),
                "quotes": quotes(provider, c["id"]),
                "verdicts": {a: {k: v for k, v in check_verdict(provider, c["id"], a).items()
                                 if k in ("state", "reason")}
                             for a, _ in c["answers"]},
            }
            for c in CHECKS
        },
    }


def build_export(providers: dict) -> dict:
    """Everything the page needs, worked out once at build time."""
    entries = providers.get("providers") if isinstance(providers, dict) else None
    if not entries:
        raise data.DataError("data/providers.yaml: no providers to build the self-check from")
    return {
        "title": TITLE,
        "notice": NOTICE,
        "states": {k: dict(v) for k, v in STATES.items()},
        "checks": [{
            "id": c["id"], "name": c["name"], "question": c["question"],
            "answers": [{"id": a, "label": label} for a, label in c["answers"]],
            "default": default_answer(c), "steps": list(c["steps"]),
        } for c in CHECKS],
        "reasons": dict(REASONS),
        "steps": dict(STEPS),
        "confirmed_note": CONFIRMED_NOTE,
        "sources_note": SOURCES_NOTE,
        "providers": [provider_export(p) for p in entries],
    }


def constant_texts() -> list[str]:
    """Every fixed sentence and label this module puts on the page. Used by the tests."""
    texts = [TITLE, QUESTION, NOTICE, PLANNED, PRIVACY, NO_SECRETS, SOURCES_NOTE, CONFIRMED_NOTE]
    texts += [t for s in STATES.values() for t in s.values()]
    for c in CHECKS:
        texts += [c["name"], c["question"], c["about"], *c["outcomes"].values()]
        texts += [label for _, label in c["answers"]]
    texts += list(REASONS.values()) + list(STEPS.values())
    return texts

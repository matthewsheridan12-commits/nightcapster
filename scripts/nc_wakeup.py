"""Wake-Up Call: the bill you could wake up to.

A model of documented controls, not a prediction of a real bill, and not financial advice.

Given a provider, a setup and an assumed spend rate, the model works out the most that could
be charged after 1, 24 and 48 hours before anything in the provider's documented controls
stops spend. This module holds three things:

1. The model: for each provider, the setup choices the data supports and the rule each
   choice switches on. Rules are written here; figures are not. Every figure a rule uses
   is copied, at build time, out of the text of a named field in data/providers.yaml. If
   that text changes so the figure can no longer be found, the build stops and says so.
2. The arithmetic (evaluate, best_single_change). site/static/js/wake-up-call.js does the
   same arithmetic in the browser; the browser checks compare the two.
3. The export: the calculator's inputs as plain JSON, for anyone to download.

Reads local files only. Licensed MIT (see LICENSES/MIT.txt).
"""

from __future__ import annotations

import math
import re

import nc_data as data

WINDOWS = (1, 24, 48)        # hours
COMPARE_AT = WINDOWS[-1]     # the window used to compare one setup with another

NOTICE = ("This is a model of documented controls, not a prediction of a real bill. "
          "It is not financial advice.")

# The provider fields the model reads. Each is exported as it is written in the YAML.
FIELDS = ("hard_cap", "alert_only_budgets", "auto_reload", "automatic_limit_increases", "enforcement_lag")

# How an incident's reported window is read from its 'amount' text. Only these phrasings
# are read; an incident with neither has no implied rate and is not offered as a start.
INCIDENT_WINDOWS = (
    (re.compile(r"\bin (\d+) hours\b"), lambda m: int(m.group(1))),
    (re.compile(r"\bin a single day\b"), lambda m: 24),
)


def one_line(text) -> str:
    return " ".join(str(text).split())


def cents(value: float) -> float:
    """Round to whole cents the same way the browser script does (half up)."""
    return math.floor(value * 100 + 0.5) / 100


ONE_CENT = 0.01
RATE_PLACES = 6


def format_usd(value: float) -> str:
    """A figure in whole cents. An amount above zero but under one cent is never shown as zero."""
    if 0 < value < ONE_CENT:
        return "less than " + format_usd(ONE_CENT)
    value = cents(value)
    if value == int(value):
        return f"US${int(value):,}"
    return f"US${value:,.2f}"


def format_rate(typed) -> str:
    """A spend rate as it was typed: up to six decimal places, not rounded to cents.

    Works on the digits that were typed, not on a float, so the browser script gives the same
    text. Past six decimal places the last place is rounded half up.
    """
    cleaned = re.sub(r"[,\s]", "", re.sub(r"^(US\$|\$)", "", str(typed).strip(), flags=re.IGNORECASE))
    if not re.fullmatch(r"\d+\.?\d*|\.\d+", cleaned):
        raise ValueError(f"not a rate in digits: {typed!r}")
    whole, _, fraction = cleaned.partition(".")
    scaled = int((whole or "0") + fraction[:RATE_PLACES].ljust(RATE_PLACES, "0"))
    if len(fraction) > RATE_PLACES and fraction[RATE_PLACES] >= "5":
        scaled += 1
    if scaled == 0 and re.search(r"[1-9]", cleaned):
        return "less than " + format_rate("0." + "0" * (RATE_PLACES - 1) + "1")
    whole_part, fraction_part = divmod(scaled, 10 ** RATE_PLACES)
    places = f"{fraction_part:0{RATE_PLACES}d}".rstrip("0")
    return f"US${whole_part:,}" + (f".{places}" if places else "")


def format_quantity(value: float, unit: str) -> str:
    if unit == "usd":
        return format_usd(value)
    n = int(value) if value == int(value) else value
    return f"{n} {unit[:-1] if n == 1 else unit}"


# ---------------------------------------------------------------------------
# Writing the model


def figure(field: str, pattern: str, unit: str, label: str, group: str, *,
           qualifier: str = "", basis: str = "documented", index: int = 1) -> dict:
    """A number to copy out of the text of one field.

    pattern must match that field's text exactly once; the number is capture group 'index'.
    group says which column of the page's table the figure belongs to.
    """
    return {"field": field, "pattern": pattern, "unit": unit, "label": label, "group": group,
            "qualifier": qualifier, "basis": basis, "index": index}


def setting(id: str, label: str, options: list[tuple[str, str]], default: str, *,
            changeable: bool = True, assumption: bool = False, when=None) -> dict:
    return {"id": id, "label": label, "changeable": changeable, "assumption": assumption,
            "default": default, "when": when, "options": [{"id": o, "label": text} for o, text in options]}


def amount(id: str, label: str, hint: str, *, max_figure: str | None = None) -> dict:
    return {"id": id, "label": label, "hint": hint, "max_figure": max_figure}


def lag(figure_key: str, text: str, basis: str = "documented") -> dict:
    return {"kind": "lag", "figure": figure_key, "basis": basis, "text": text}


def unknown(basis: str, text: str) -> dict:
    """An overshoot of unknown size. basis is 'documented_no_figure' or 'not_documented'."""
    return {"kind": "unknown", "figure": None, "basis": basis, "text": text}


def stop(id: str, label: str, when, ceiling: list[str], overshoot: dict, cites: list[str],
         caveats: tuple[str, ...] = ()) -> dict:
    """A documented stopping condition. ceiling lists amounts ('amount:ID') and figures ('figure:KEY') to add up."""
    terms = []
    for term in ceiling:
        kind, _, key = term.partition(":")
        terms.append({kind: key})
    return {"id": id, "label": label, "when": when, "ceiling": terms, "overshoot": overshoot,
            "cites": cites, "caveats": list(caveats)}


def note(text: str, cites: list[str], when=None, *, no_stop: bool = False, rate_times: str | None = None,
         incident: str | None = None) -> dict:
    """Something the data says about a setup. no_stop marks a reason that nothing stops spend.

    incident names a record in incidents/incidents.yaml that the page links beside the note.
    """
    return {"text": text, "when": when, "cites": cites, "no_stop": no_stop, "rate_times": rate_times,
            "incident": incident}

NO_LAG_FOUND = "The dataset found no statement about delay or overshoot for this provider, so any overshoot is unknown."

MODELS: dict[str, dict] = {}

# -- OpenAI -------------------------------------------------------------------
MODELS["openai"] = {
    "figures": {},
    "settings": [
        setting("hard_limit", "Hard spend limit", [
            ("off", "No hard limit: spend alerts only, or a spend limit without the hard-limit switch"),
            ("on", "Hard limit switched on and covering this traffic"),
        ], "off"),
        setting("reload", "Prepaid auto-reload", [
            ("on", "On, with no monthly reload limit (on by default during prepaid setup)"),
            ("on_limit", "On, with a monthly reload limit"),
            ("off", "Off"),
        ], "on"),
    ],
    "amounts": [amount("hard_limit_amount", "Hard limit amount, US dollars a month",
                       "Used when the hard limit is switched on.")],
    "stops": [
        stop("hard_limit", "Hard spend limit", [{"hard_limit": "on"}], ["amount:hard_limit_amount"],
             unknown("documented_no_figure",
                     "OpenAI documents that enforcement is not instantaneous and that recorded spend can slightly "
                     "exceed the configured amount. No figure is given, so the overshoot is unknown."),
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ("A hard limit on one API key only affects requests made with that key; other keys continue unless "
              "another limit applies.",)),
    ],
    "notes": [
        note('Spend alerts send a notification and API traffic continues. A spend limit without the '
             '"Enforce a hard limit" switch is not a hard limit.',
             ["alert_only_budgets", "hard_cap.behavior"], [{"hard_limit": "off"}], no_stop=True),
        note("Auto-reload refills a prepaid balance, so the balance is not counted as a stop.",
             ["auto_reload.detail"], [{"reload": "on"}], no_stop=True),
        note('A monthly reload limit caps automatic purchases only. The dataset quotes OpenAI: "A recharge limit '
             'is not an API usage limit." It is not counted as a stop.',
             ["auto_reload.detail"], [{"reload": "on_limit"}], no_stop=True),
        note("The dataset does not say what happens to API requests when a prepaid balance reaches zero, so the "
             "balance is not counted as a stop. That is a gap in the dataset, not a statement about OpenAI.",
             ["auto_reload.detail"], [{"reload": "off"}], no_stop=True),
        note("OpenAI also assigns an approved monthly usage limit by usage tier. The dataset gives no amounts and "
             "did not check how tiers rise, so it is not used here.",
             ["automatic_limit_increases.detail"]),
    ],
}

# -- Anthropic ----------------------------------------------------------------
MODELS["anthropic"] = {
    "figures": {
        "start_cap": figure("hard_cap.behavior", r"Start \$([\d,]+)", "usd", "Start tier cap, a month", "cap"),
        "build_cap": figure("hard_cap.behavior", r"Build \$([\d,]+)", "usd", "Build tier cap, a month", "cap"),
        "scale_cap": figure("hard_cap.behavior", r"Scale \$([\d,]+) USD", "usd", "Scale tier cap, a month", "cap"),
    },
    "settings": [
        setting("tier", "Usage tier", [
            ("start", "Start ({start_cap} a month)"),
            ("build", "Build ({build_cap} a month)"),
            ("scale", "Scale ({scale_cap} a month)"),
            ("custom", "Custom (no monthly cap)"),
        ], "start", changeable=False),
        setting("own_limit", "Your own lower spend limit, for the organization or workspace", [
            ("off", "Not set"),
            ("on", "Set"),
        ], "off"),
        setting("tier_move", "Assumption: an automatic move to a higher tier", [
            ("none", "Not assumed. The tier stays where it is inside the window"),
            ("up", "Assume the organization moves up one tier inside the window"),
        ], "none", changeable=False, assumption=True, when=[{"tier": ["start", "build"]}]),
    ],
    "amounts": [amount("own_limit_amount", "Your own limit, US dollars a month", "Used when your own limit is set.")],
    "stops": [
        stop("own_limit", "Your own spend limit", [{"own_limit": "on"}], ["amount:own_limit_amount"],
             unknown("not_documented", NO_LAG_FOUND),
             ["hard_cap.behavior", "hard_cap.conditions", "automatic_limit_increases.detail", "enforcement_lag.detail"],
             ("A self-set limit cannot exceed the tier cap. Your own lower limit is not raised by an automatic "
              "tier move.",)),
        stop("tier_start", "Start tier cap", [{"tier": "start", "tier_move": "none"}], ["figure:start_cap"],
             unknown("not_documented", NO_LAG_FOUND), ["hard_cap.behavior", "enforcement_lag.detail"]),
        stop("tier_build", "Build tier cap", [{"tier": "build", "tier_move": "none"}], ["figure:build_cap"],
             unknown("not_documented", NO_LAG_FOUND), ["hard_cap.behavior", "enforcement_lag.detail"]),
        stop("tier_build_assumed", "Build tier cap, after an assumed move up from Start",
             [{"tier": "start", "tier_move": "up"}], ["figure:build_cap"],
             unknown("not_documented", NO_LAG_FOUND),
             ["hard_cap.behavior", "automatic_limit_increases.detail", "enforcement_lag.detail"],
             ("This is an assumption you switched on. The dataset says tiers rise automatically over time but "
              "gives no thresholds or timing.",)),
        stop("tier_scale", "Scale tier cap", [{"tier": "scale"}], ["figure:scale_cap"],
             unknown("not_documented", NO_LAG_FOUND), ["hard_cap.behavior", "enforcement_lag.detail"]),
        stop("tier_scale_assumed", "Scale tier cap, after an assumed move up from Build",
             [{"tier": "build", "tier_move": "up"}], ["figure:scale_cap"],
             unknown("not_documented", NO_LAG_FOUND),
             ["hard_cap.behavior", "automatic_limit_increases.detail", "enforcement_lag.detail"],
             ("This is an assumption you switched on. The dataset says tiers rise automatically over time but "
              "gives no thresholds or timing.",)),
    ],
    "notes": [
        note("The Custom tier has no monthly cap; limits are arranged with the account team.",
             ["hard_cap.behavior"], [{"tier": "custom", "own_limit": "off"}], no_stop=True),
        note('Tier caps can rise without a separate request: organizations "can move to a higher tier over time '
             'as they use the API." The dataset gives no thresholds or timing, so the model applies a tier move '
             "only if you switch that assumption on.",
             ["automatic_limit_increases.detail"], [{"tier": ["start", "build"]}]),
        note("Spend alerts or notification-only budgets are not documented for this provider in the dataset.",
             ["alert_only_budgets.detail"]),
        note("Auto-reload of credits is optional. The dataset does not say what happens at a zero balance, so no "
             "balance stop is counted.", ["auto_reload.detail"]),
    ],
}

# -- Google -------------------------------------------------------------------
_GOOGLE_UPGRADE = ("This is an assumption you switched on: the payment and waiting-period conditions were already "
                   "met before the window. Upgrades usually reflect within about {upgrade_minutes}; the model does "
                   "not pause spend for that.")
_GOOGLE_TIER3 = ("Tier 3's cap is documented as a range, {tier3_cap_low} to {tier3_cap_high} a month. The top of the "
                 "range is used. The dataset's text on automatic increases writes the top of the range with a plus "
                 "sign, so the real ceiling may be higher.")
_GOOGLE_UPGRADES = ("Automatic upgrades are documented: Tier 2 needs {tier2_paid} paid and {tier2_days} since first "
                    "payment; Tier 3 needs {tier3_paid} paid and {tier3_days}. A new account cannot meet those waiting "
                    "periods inside the window, so no upgrade is applied unless you switch the assumption on.")
# Where the Tier 1 figure can be too low. The quoted words are checked against the data when the site is built.
_GOOGLE_TIER1_FLOOR = ("The {tier1_cap} Tier 1 figure holds only for an account that has not met the Tier 2 and "
                       "Tier 3 conditions, and for an account that has met them it is a floor, not a maximum: the "
                       "dataset records a reported case, per The Register, in which \"Google confirmed that usage "
                       "driven by an attacker triggered an automatic raise\" of one developer's {tier1_cap} tier.")
_GOOGLE_RAISE_INCIDENT = "2026-04-gemini-12k-tier-upgrade"       # an incident id, checked against incidents.yaml
_GOOGLE_TIER_LAG = unknown("not_documented", "The dataset gives no delay figure for the billing-account tier cap, "
                                             "so any overshoot is unknown.")
_GOOGLE_TIER_CITES = ["hard_cap.behavior", "enforcement_lag.detail"]
_GOOGLE_UPGRADE_CITES = ["hard_cap.behavior", "automatic_limit_increases.detail", "enforcement_lag.detail"]

MODELS["google"] = {
    "figures": {
        "tier1_cap": figure("hard_cap.behavior", r"Tier 1 \$([\d,]+)", "usd", "Tier 1 cap, a month", "cap"),
        "tier2_cap": figure("hard_cap.behavior", r"Tier 2 \$([\d,]+)", "usd", "Tier 2 cap, a month", "cap"),
        "tier3_cap_low": figure("hard_cap.behavior", r"Tier 3 \$([\d,]+) - \$([\d,]+) per month", "usd",
                                "Tier 3 cap, a month, bottom of the range", "cap"),
        "tier3_cap_high": figure("hard_cap.behavior", r"Tier 3 \$([\d,]+) - \$([\d,]+) per month", "usd",
                                 "Tier 3 cap, a month, top of the range", "cap", index=2),
        "prepaid_max": figure("auto_reload.detail", r"Maximum prepaid credits are \$([\d,]+)", "usd",
                              "Maximum prepaid credits", "reload"),
        "tier2_paid": figure("automatic_limit_increases.detail", r"Tier 2 needs \$([\d,]+) paid \+ (\d+) days",
                             "usd", "Tier 2 needs this much paid", "increase"),
        "tier2_days": figure("automatic_limit_increases.detail", r"Tier 2 needs \$([\d,]+) paid \+ (\d+) days",
                             "days", "Tier 2 needs this long since first payment", "increase", index=2),
        "tier3_paid": figure("automatic_limit_increases.detail", r"Tier 3 needs \$([\d,]+) paid \+ (\d+) days",
                             "usd", "Tier 3 needs this much paid", "increase"),
        "tier3_days": figure("automatic_limit_increases.detail", r"Tier 3 needs \$([\d,]+) paid \+ (\d+) days",
                             "days", "Tier 3 needs this long since first payment", "increase", index=2),
        "upgrade_minutes": figure("automatic_limit_increases.detail", r"reflect within about (\d+) minutes",
                                  "minutes", "An upgrade usually shows", "increase", qualifier="within about"),
        "project_cap_lag": figure("enforcement_lag.detail", r"AI Studio project cap: about (\d+) minutes of overage",
                                  "minutes", "AI Studio project cap, overage", "lag", qualifier="about"),
        "graph_delay": figure("enforcement_lag.detail", r"take up to (\d+) hours to update", "hours",
                              "Cost graphs (a display delay, not a spend stop)", "display", qualifier="up to"),
    },
    "settings": [
        setting("billing", "Billing plan for the Gemini API", [
            ("postpay", "Postpay"),
            ("prepay", "Prepay, with prepaid credits (maximum {prepaid_max})"),
        ], "postpay"),
        setting("auto_reload", "Prepay auto-reload", [
            ("off", "Off"),
            ("on", "On"),
        ], "off", when=[{"billing": "prepay"}]),
        setting("tier", "Billing-account tier cap for the Gemini API", [
            ("t1", "Tier 1 ({tier1_cap} a month)"),
            ("t2", "Tier 2 ({tier2_cap} a month)"),
            ("t3", "Tier 3 ({tier3_cap_low} to {tier3_cap_high} a month)"),
            ("none", "No tier cap in place in this setup"),
        ], "t1", changeable=False),
        setting("upgrades", "Assumption: an automatic tier upgrade inside the window", [
            ("none", "Not assumed. The waiting periods are not met, so no upgrade applies"),
            ("t2", "Assume Tier 2's conditions are already met: {tier2_paid} paid and {tier2_days} since first payment"),
            ("t3", "Assume Tier 3's conditions are already met: {tier3_paid} paid and {tier3_days} since first payment"),
        ], "none", changeable=False, assumption=True, when=[{"tier": ["t1", "t2"]}]),
        setting("project_cap", "AI Studio project spend cap", [
            ("off", "Not set"),
            ("on", "Set for the project"),
        ], "off"),
        setting("budget", "Cloud Billing budget", [
            ("none", "None"),
            ("alerts", "Alerts-only budget"),
            ("cap", "Spend cap budget, for one project and one eligible service"),
        ], "alerts"),
    ],
    "amounts": [
        amount("prepaid_credits", "Prepaid credits you hold, US dollars",
               "Used on Prepay with auto-reload off. The documented maximum is {prepaid_max}, and that is used if you "
               "type nothing or type more.", max_figure="prepaid_max"),
        amount("project_cap_amount", "AI Studio project spend cap, US dollars a month",
               "Used when the project spend cap is set."),
        amount("budget_cap_amount", "Cloud Billing spend cap budget, US dollars a month",
               "Used when the budget is a spend cap budget."),
    ],
    "stops": [
        stop("prepaid", "Prepaid credits run out", [{"billing": "prepay", "auto_reload": "off"}],
             ["amount:prepaid_credits"],
             unknown("not_documented", "The dataset does not quote Google on what happens when prepaid credits "
                                       "reach zero, so any overshoot is unknown."),
             ["auto_reload.detail"],
             ("This is the model's reading of Prepay: credits are treated as running out. The dataset gives the "
              "maximum prepaid credits ({prepaid_max}) but does not quote Google on what happens at zero.",)),
        stop("tier1", "Tier 1 cap", [{"tier": "t1", "upgrades": "none"}], ["figure:tier1_cap"],
             _GOOGLE_TIER_LAG, _GOOGLE_TIER_CITES),
        stop("tier2", "Tier 2 cap", [{"tier": "t2", "upgrades": ["none", "t2"]}], ["figure:tier2_cap"],
             _GOOGLE_TIER_LAG, _GOOGLE_TIER_CITES),
        stop("tier2_assumed", "Tier 2 cap, after an assumed automatic upgrade", [{"tier": "t1", "upgrades": "t2"}],
             ["figure:tier2_cap"], _GOOGLE_TIER_LAG, _GOOGLE_UPGRADE_CITES, (_GOOGLE_UPGRADE,)),
        stop("tier3", "Tier 3 cap", [{"tier": "t3"}], ["figure:tier3_cap_high"],
             _GOOGLE_TIER_LAG, _GOOGLE_UPGRADE_CITES, (_GOOGLE_TIER3,)),
        stop("tier3_assumed", "Tier 3 cap, after assumed automatic upgrades", [{"tier": ["t1", "t2"], "upgrades": "t3"}],
             ["figure:tier3_cap_high"], _GOOGLE_TIER_LAG, _GOOGLE_UPGRADE_CITES, (_GOOGLE_UPGRADE, _GOOGLE_TIER3)),
        stop("project_cap", "AI Studio project spend cap", [{"project_cap": "on"}], ["amount:project_cap_amount"],
             lag("project_cap_lag", "Google documents about {project_cap_lag} of overage for the AI Studio project "
                                    "cap. That time at your rate is added."),
             ["hard_cap.behavior", "enforcement_lag.detail"],
             ('Google labels this cap "Experimental". Batch mode and agent sessions "may incur overages beyond '
              'your project spend cap"; the dataset gives no figure for those.',)),
        stop("budget_cap", "Cloud Billing spend cap budget", [{"budget": "cap"}], ["amount:budget_cap_amount"],
             unknown("documented_no_figure",
                     'Google says enforcement "isn\'t instant and any cost overages are billed as normal", and '
                     "in-flight requests finish and accrue charges. No figure is given, so the overshoot is unknown."),
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ("A spend cap budget covers one project and one eligible service, is monthly only, and uses "
              "estimated list-price costs that exclude credits.",)),
    ],
    "notes": [
        note('An alerts-only budget does not stop spend. The dataset quotes Google: an alerts-only budget '
             '"doesn\'t automatically cap Google Cloud or Google Maps Platform usage or spending."',
             ["alert_only_budgets"], [{"budget": "alerts"}], no_stop=True),
        note("Postpay accounts are charged at the end of the month or when costs reach the tier spend cap. Being "
             "charged is not a stop.", ["auto_reload.detail"], [{"billing": "postpay"}], no_stop=True),
        note("Auto-reload refills prepaid credits, so the balance is not counted as a stop. The dataset records "
             "an optional monthly auto-charge limit but not what happens to usage when it is reached, so it is "
             "not used.", ["auto_reload.detail"], [{"billing": "prepay", "auto_reload": "on"}], no_stop=True),
        note("No tier cap is counted. The dataset describes the tier cap for the Gemini API, and says spend caps "
             "are not available for Invoiced (offline) billing accounts.",
             ["hard_cap.behavior", "hard_cap.conditions"], [{"tier": "none"}], no_stop=True),
        note(_GOOGLE_UPGRADES + " " + _GOOGLE_TIER1_FLOOR,
             ["automatic_limit_increases.detail"], [{"tier": "t1", "upgrades": "none"}],
             incident=_GOOGLE_RAISE_INCIDENT),
        note(_GOOGLE_UPGRADES, ["automatic_limit_increases.detail"], [{"tier": "t2", "upgrades": "none"}]),
        note("Cost graphs on the AI Studio Billing and Spend pages can take up to {graph_delay} to update. That "
             "is a display delay, not a spend stop, and it is not used in the arithmetic.",
             ["enforcement_lag.detail"]),
    ],
}

# -- xAI ----------------------------------------------------------------------
_XAI_CITES = ["hard_cap.behavior", "auto_reload.detail", "enforcement_lag.detail"]
_XAI_SOFT = ('The Management API calls the postpaid limit a "soft" limit, while the billing page describes it as '
             "stopping responses. Whether it can be exceeded in practice is not verified.")
_XAI_TOPUP = "A prepaid balance is only a cap if auto top-up is off or its monthly maximum is low."

MODELS["xai"] = {
    "figures": {},
    "settings": [
        setting("billing", "Billing", [
            ("prepaid", "Prepaid credits only (the default)"),
            ("invoiced", "Invoiced monthly billing enabled, with a postpaid spending limit"),
        ], "prepaid", changeable=False),
        setting("auto_topup", "Auto top-up", [
            ("off", "Off"),
            ("on", "On, with a monthly maximum for top-ups"),
        ], "off"),
    ],
    "amounts": [
        amount("credits", "Prepaid credits you hold, US dollars", "Always used."),
        amount("topup_max", "Monthly maximum for auto top-ups, US dollars", "Used when auto top-up is on."),
        amount("postpaid_limit", "Postpaid spending limit, US dollars a month", "Used with invoiced billing."),
    ],
    "stops": [
        stop("prepaid", "Prepaid credits are depleted", [{"billing": "prepaid", "auto_topup": "off"}],
             ["amount:credits"], unknown("not_documented", NO_LAG_FOUND), _XAI_CITES),
        stop("prepaid_topup", "Prepaid credits and the month's top-ups are depleted",
             [{"billing": "prepaid", "auto_topup": "on"}], ["amount:credits", "amount:topup_max"],
             unknown("not_documented", NO_LAG_FOUND), _XAI_CITES, (_XAI_TOPUP,)),
        stop("postpaid", "Prepaid credits are depleted and the postpaid limit is reached",
             [{"billing": "invoiced", "auto_topup": "off"}], ["amount:credits", "amount:postpaid_limit"],
             unknown("not_documented", NO_LAG_FOUND), _XAI_CITES + ["hard_cap.conditions"], (_XAI_SOFT,)),
        stop("postpaid_topup", "Prepaid credits, the month's top-ups and the postpaid limit are all used",
             [{"billing": "invoiced", "auto_topup": "on"}],
             ["amount:credits", "amount:topup_max", "amount:postpaid_limit"],
             unknown("not_documented", NO_LAG_FOUND), _XAI_CITES + ["hard_cap.conditions"], (_XAI_SOFT, _XAI_TOPUP)),
    ],
    "notes": [
        note('The spend management card shows a warning before the monthly limit you set is reached. The dataset '
             'says: "This is a warning, not a stop."', ["alert_only_budgets"]),
        note("The dataset does not say whether auto top-up is on or off by default.", ["auto_reload.detail"]),
    ],
}

# -- Perplexity ---------------------------------------------------------------
MODELS["perplexity"] = {
    "figures": {},
    "settings": [
        setting("auto_reload", "Auto reload", [
            ("on", "On"),
            ("off", "Off"),
        ], "on"),
    ],
    "amounts": [amount("credits", "Credit balance you hold, US dollars", "Used when auto reload is off.")],
    "stops": [
        stop("credits", "Credits run out", [{"auto_reload": "off"}], ["amount:credits"],
             unknown("not_documented", NO_LAG_FOUND),
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ('The dataset quotes Perplexity: "If you run out of credits, your API keys will be blocked until you '
              'add to your credit balance."',)),
    ],
    "notes": [
        note("Auto reload removes the prepaid balance as a limit.", ["auto_reload.detail"],
             [{"auto_reload": "on"}], no_stop=True),
        note("No configurable monthly spend cap was found in the docs checked, and no budget or alert product is "
             "documented in the dataset.", ["hard_cap.behavior", "alert_only_budgets.detail"]),
        note("The dataset does not say whether auto reload is on or off by default.", ["auto_reload.detail"]),
    ],
}

# -- OpenRouter ---------------------------------------------------------------
_OPENROUTER_LAG = unknown("not_documented", "The dataset records that OpenRouter rejects the next request once a "
                                            "limit is reached, and gives no overshoot figure, so any overshoot is unknown.")

MODELS["openrouter"] = {
    "figures": {},
    "settings": [
        setting("key_limit", "Credit limit on the key in use", [
            ("off", "No limit on the key"),
            ("on", "Limit set on the key"),
        ], "off"),
        setting("workspace_budget", "Workspace budget", [
            ("off", "Not set"),
            ("on", "Set"),
        ], "off"),
        setting("auto_topup", "Auto top-up", [
            ("on", "On"),
            ("off", "Off"),
        ], "on"),
    ],
    "amounts": [
        amount("key_limit_amount", "Key credit limit, US dollars", "Used when the key has a limit."),
        amount("workspace_budget_amount", "Workspace budget, US dollars", "Used when a workspace budget is set."),
        amount("credits", "Credit balance you hold, US dollars", "Used when auto top-up is off."),
    ],
    "stops": [
        stop("key_limit", "Key credit limit", [{"key_limit": "on"}], ["amount:key_limit_amount"], _OPENROUTER_LAG,
             ["hard_cap.behavior", "enforcement_lag.detail"]),
        stop("workspace_budget", "Workspace budget", [{"workspace_budget": "on"}], ["amount:workspace_budget_amount"],
             _OPENROUTER_LAG, ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ('Workspace budgets count only OpenRouter credit spend unless "Include BYOK spend" is turned on.',)),
        stop("balance", "Credit balance runs out", [{"auto_topup": "off"}], ["amount:credits"], _OPENROUTER_LAG,
             ["hard_cap.conditions", "auto_reload.detail", "enforcement_lag.detail"],
             ('The dataset quotes OpenRouter: a key with no limit "lets a leaked key or a runaway agent spend your '
              'entire balance, including any auto top-ups". The model reads that as: with auto top-up off, the '
              "balance is the most that can be spent.",)),
    ],
    "notes": [
        note("Auto top-up replenishes the balance when it falls below the set threshold, so the balance is not "
             "counted as a stop.", ["auto_reload.detail"], [{"auto_topup": "on"}], no_stop=True),
        note("No alert-only budget product is documented for this provider in the dataset.",
             ["alert_only_budgets.detail"]),
    ],
}

# -- Azure --------------------------------------------------------------------
MODELS["azure"] = {
    "figures": {
        "change_lag": figure("enforcement_lag.detail", r"changes take up to (\d+) minutes", "minutes",
                             "A new or changed cost control takes effect", "lag", qualifier="within up to"),
        "budget_eval": figure("enforcement_lag.detail", r"budgets evaluate every (\d+) hours", "hours",
                              "Cost Management budgets (alerts only) are evaluated", "lag", qualifier="every"),
    },
    "settings": [
        setting("control", "Spending control", [
            ("none", "None"),
            ("alerts", "Alerts only: a Cost Management budget, or a Foundry cost control that sends an alert"),
            ("block_project", "Foundry cost control that blocks usage, set on a project"),
            ("block_resource", "Foundry cost control that blocks usage, set on the Foundry resource"),
        ], "alerts"),
    ],
    "amounts": [amount("block_amount", "Block usage threshold, US dollars",
                       "Used when a cost control on the Foundry resource blocks usage.")],
    "stops": [
        stop("block", "Foundry cost control blocks usage", [{"control": "block_resource"}], ["amount:block_amount"],
             unknown("documented_no_figure",
                     "The request that crosses a threshold can still complete, and the dataset quotes Microsoft: "
                     '"If Foundry can\'t check a request against its cost controls in time, the request runs." '
                     "No figure is given, so the overshoot is unknown."),
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ('Cost controls are a public preview, "without a service-level agreement".',
              '"Every cost control has an end date" and must be edited before it passes.',
              "The running total is not reconciled with your bill.")),
    ],
    "notes": [
        note('The dataset quotes Microsoft on Cost Management budgets: "Resources aren\'t affected, and your '
             'consumption isn\'t stopped." A Foundry cost control with a Send alert action only notifies.',
             ["alert_only_budgets"], [{"control": "alerts"}], no_stop=True),
        note("Cost Management budgets are evaluated against cost data every {budget_eval}. At your rate that is "
             "up to {{amount}} spent before an alert is even evaluated. This is an alert delay, not a stop.",
             ["alert_only_budgets", "enforcement_lag.detail"], [{"control": "alerts"}], rate_times="budget_eval"),
        note('A project\'s cost controls count chat-completions requests but "don\'t block them"; a cost control '
             "on the Foundry resource is needed to block those. The model shows the worst case, so no stop is "
             "counted for a control set on a project.",
             ["hard_cap.conditions"], [{"control": "block_project"}], no_stop=True),
        note("A new or changed cost control can take up to {change_lag} to apply. At your rate that is up to "
             "{{amount}} before a control you have just changed takes effect. It is not added to the figures above.",
             ["hard_cap.conditions", "enforcement_lag.detail"],
             [{"control": ["block_project", "block_resource"]}], rate_times="change_lag"),
        note("Azure bills in arrears on a subscription, so there is no prepaid balance to run out.",
             ["auto_reload.detail"]),
    ],
}

# -- AWS Bedrock --------------------------------------------------------------
MODELS["aws_bedrock"] = {
    "figures": {
        "reported_lag": figure("enforcement_lag.detail", r'"lags up to (\d+) hours"', "hours",
                               "Billing data behind budget actions lags (reported by InfoQ, not documented by AWS)",
                               "lag", qualifier="up to", basis="reported"),
    },
    "settings": [
        setting("account", "Where the usage runs", [
            ("standalone", "A standalone account"),
            ("member", "A member account of an AWS Organization"),
            ("management", "The organization's management account"),
        ], "standalone", changeable=False),
        setting("budget", "Budget", [
            ("none", "None"),
            ("alerts", "Notifications only: ordinary AWS Budgets, or AI cost budgets for users and groups"),
            ("block", "Account-level AI budget that blocks Bedrock, created from the management account"),
        ], "alerts"),
    ],
    "amounts": [amount("budget_amount", "AI budget limit, US dollars", "Used when a blocking AI budget applies.")],
    "stops": [
        stop("block", "AI budget blocks new Bedrock requests", [{"account": "member", "budget": "block"}],
             ["amount:budget_amount"],
             lag("reported_lag", "Reported, not documented: billing data that budget actions rely on lags up to "
                                 "{reported_lag}. That time at your rate is added, and labelled as reported.",
                 basis="reported"),
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ("The budget must be created from the management account of an AWS Organization with SCPs turned on.",
              "The budget must cover only Bedrock with All models selected; filtering by provider or model turns "
              "blocking off.")),
    ],
    "notes": [
        note('The dataset quotes AWS: "You can\'t block usage from a budget in a member account or a standalone '
             'account." No stop is counted for a standalone account.',
             ["hard_cap.conditions"], [{"account": "standalone", "budget": "block"}], no_stop=True),
        note('When the blocking policy is attached to the organization root it applies to "every account in the '
             'organization except the management account", so usage in the management account itself is not '
             "blocked that way.", ["hard_cap.conditions"], [{"account": "management", "budget": "block"}], no_stop=True),
        note('AI cost budgets for users and groups "support notifications and don\'t block usage", and ordinary '
             "AWS Budgets notifications do not by themselves stop Bedrock.",
             ["hard_cap.conditions", "alert_only_budgets"], [{"budget": "alerts"}], no_stop=True),
        note("The lag figure for AWS comes from reporting, not from AWS's own pages, which give no figure. It is "
             "labelled reported wherever it is used.", ["enforcement_lag.detail"]),
        note("AWS bills in arrears, so there is no prepaid balance to run out.", ["auto_reload.detail"]),
    ],
}

# -- Mistral ------------------------------------------------------------------
_MISTRAL_LAG = unknown("not_documented", "The dataset found no figure for delay or overshoot, so any overshoot is unknown.")

MODELS["mistral"] = {
    "figures": {},
    "settings": [
        setting("limit", "Spending limit covering this traffic", [
            ("off", "Not set"),
            ("on", "Set"),
        ], "off"),
        setting("billing", "Billing", [
            ("payg", "Pay-as-you-go beyond included monthly usage"),
            ("prepaid", "Prepaid credits"),
        ], "payg", changeable=False),
        setting("overage_cap", "Monthly overage spending cap", [
            ("off", "Not set"),
            ("on", "Set"),
        ], "off", when=[{"billing": "payg"}]),
        setting("auto_recharge", "Auto recharge", [
            ("on", "On"),
            ("off", "Off"),
        ], "on", when=[{"billing": "prepaid"}]),
    ],
    "amounts": [
        amount("limit_amount", "Spending limit, US dollars", "Used when a spending limit is set."),
        amount("overage_cap_amount", "Monthly overage spending cap, US dollars", "Used on pay-as-you-go when the cap is set."),
        amount("credits", "Prepaid credits you hold, US dollars", "Used on prepaid credits with auto recharge off."),
    ],
    "stops": [
        stop("limit", "Spending limit", [{"limit": "on"}], ["amount:limit_amount"], _MISTRAL_LAG,
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ("Keys created by a service account count toward no user, and some older monthly workspace limits "
              "count API usage only.",)),
        stop("overage_cap", "Monthly overage spending cap", [{"billing": "payg", "overage_cap": "on"}],
             ["amount:overage_cap_amount"], _MISTRAL_LAG, ["hard_cap.behavior", "enforcement_lag.detail"],
             ("The cap limits pay-as-you-go spend billed after included monthly usage.",)),
        stop("credits", "Prepaid credits reach zero", [{"billing": "prepaid", "auto_recharge": "off"}],
             ["amount:credits"], _MISTRAL_LAG, ["hard_cap.behavior", "auto_reload.detail", "enforcement_lag.detail"]),
    ],
    "notes": [
        note("Auto recharge removes zero balance as a stop.", ["auto_reload.detail"],
             [{"billing": "prepaid", "auto_recharge": "on"}], no_stop=True),
        note("Emails are sent as spend nears and reaches a spending limit. Those emails notify; the limit itself "
             "blocks.", ["alert_only_budgets"]),
        note("The dataset does not say whether auto recharge is on or off by default.", ["auto_reload.detail"],
             [{"billing": "prepaid"}]),
    ],
}

# -- Groq ---------------------------------------------------------------------
MODELS["groq"] = {
    "figures": {
        "lag_low": figure("enforcement_lag.detail", r"There's a (\d+)-(\d+) minute delay in spend tracking",
                          "minutes", "Delay in spend tracking, shortest", "lag", qualifier="from"),
        "lag_high": figure("enforcement_lag.detail", r"There's a (\d+)-(\d+) minute delay in spend tracking",
                           "minutes", "Delay in spend tracking, longest", "lag", qualifier="up to", index=2),
    },
    "settings": [
        setting("limit", "Monthly organization spend limit", [
            ("none", "None"),
            ("alerts", "Usage alerts only"),
            ("on", "Spend limit set (paid tier)"),
        ], "alerts"),
    ],
    "amounts": [amount("limit_amount", "Monthly spend limit, US dollars", "Used when a spend limit is set.")],
    "stops": [
        stop("limit", "Monthly spend limit", [{"limit": "on"}], ["amount:limit_amount"],
             lag("lag_high", "Groq documents a delay in spend tracking of {lag_low} to {lag_high}. The longer "
                             "time at your rate is added."),
             ["hard_cap.behavior", "hard_cap.conditions", "enforcement_lag.detail"],
             ("One shared limit for all keys. It needs the paid tier and organization-owner permission.",)),
    ],
    "notes": [
        note("Usage alerts are emails at thresholds you choose. Alerts do not stop calls.",
             ["alert_only_budgets"], [{"limit": "alerts"}], no_stop=True),
        note("Progressive billing triggers invoices at set usage thresholds. The dataset says that is separate "
             "from the spend limit.", ["auto_reload.detail"]),
    ],
}

# -- DeepSeek -----------------------------------------------------------------
MODELS["deepseek"] = {
    "figures": {},
    "settings": [],
    "amounts": [amount("balance", "Balance you hold, US dollars", "Always used.")],
    "stops": [
        stop("balance", "Balance runs out", None, ["amount:balance"], unknown("not_documented", NO_LAG_FOUND),
             ["hard_cap.behavior", "enforcement_lag.detail"],
             ('The account is prepaid. The dataset quotes DeepSeek: "402 - Insufficient Balance. Cause: You have '
              'run out of balance."',)),
    ],
    "notes": [
        note("No configurable spend cap, budget or alert product, or auto top-up was found in the docs checked, "
             "so the dataset records no setting to change for this provider.",
             ["hard_cap.behavior", "alert_only_budgets.detail", "auto_reload.detail"]),
    ],
}

# -- Together AI --------------------------------------------------------------
MODELS["together"] = {
    "figures": {},
    "settings": [
        setting("auto_recharge", "Auto-recharge", [
            ("on", "On"),
            ("off", "Off"),
        ], "on"),
    ],
    "amounts": [amount("balance", "Prepaid balance you hold, US dollars", "Used when auto-recharge is off.")],
    "stops": [
        stop("balance", "Prepaid balance reaches zero", [{"auto_recharge": "off"}], ["amount:balance"],
             unknown("documented_no_figure",
                     'The dataset quotes Together: "Metering has a short delay, so some usage can arrive after the '
                     'balance reaches zero" and "The cut-off does not guarantee an exact spending cap." No figure '
                     "is given, so the overshoot is unknown."),
             ["hard_cap.behavior", "enforcement_lag.detail"]),
    ],
    "notes": [
        note('Auto-recharge buys credits when the balance falls below a threshold. The dataset quotes Together: '
             'it "does not cap spend."', ["auto_reload.detail"], [{"auto_recharge": "on"}], no_stop=True),
        note('Spend alerts notify admins. The dataset quotes Together: "Alerts never stop or slow your usage."',
             ["alert_only_budgets"]),
        note('Organization and project budgets are listed as "coming soon", and API keys do not currently '
             "support independent spending limits.", ["hard_cap.conditions"]),
    ],
}

# -- Fireworks AI -------------------------------------------------------------
MODELS["fireworks"] = {
    "figures": {},
    "settings": [
        setting("account", "Account type", [
            ("self", "Self-serve account"),
            ("enterprise", "Enterprise account"),
        ], "self", changeable=False),
    ],
    "amounts": [amount("limit_amount", "Monthly spend limit, US dollars", "Used on a self-serve account.")],
    "stops": [
        stop("limit", "Monthly spend limit", [{"account": "self"}], ["amount:limit_amount"],
             unknown("not_documented", "The dataset found no figure for delay or overshoot, so any overshoot is unknown."),
             ["hard_cap.behavior", "hard_cap.conditions", "automatic_limit_increases.detail", "enforcement_lag.detail"],
             ("For legacy self-serve postpaid accounts the tier sets the maximum monthly limit, and tiers rise as "
              "you spend or add credits. A limit you set yourself is not stated to rise automatically.",)),
    ],
    "notes": [
        note('The dataset quotes Fireworks: "The suspension behavior described here does not apply to Enterprise '
             'accounts. Their monthly spend alerts are informational."',
             ["hard_cap.conditions", "alert_only_budgets"], [{"account": "enterprise"}], no_stop=True),
        note('The dataset quotes Fireworks: "Auto Reload is separate from the spend limit." It does not change '
             "how much usage the account can accrue during the month.", ["auto_reload.detail"]),
    ],
}

# -- Replicate ----------------------------------------------------------------
MODELS["replicate"] = {
    "figures": {},
    "settings": [
        setting("billing", "Billing", [
            ("arrears", "Billed in arrears"),
            ("prepaid", "Prepaid credit"),
        ], "arrears", changeable=False),
        setting("auto_reload", "Auto reload", [
            ("on", "On"),
            ("off", "Off"),
        ], "on", when=[{"billing": "prepaid"}]),
    ],
    "amounts": [amount("balance", "Prepaid credit you hold, US dollars", "Used on prepaid credit with auto reload off.")],
    "stops": [
        stop("balance", "Prepaid credit reaches zero", [{"billing": "prepaid", "auto_reload": "off"}],
             ["amount:balance"],
             unknown("documented_no_figure",
                     'The dataset quotes Replicate: "In rare cases, a prediction may run over your credit balance." '
                     "No figure is given, so the overshoot is unknown."),
             ["hard_cap.behavior", "enforcement_lag.detail"]),
    ],
    "notes": [
        note("Accounts billed in arrears have no documented cap.", ["hard_cap.behavior"],
             [{"billing": "arrears"}], no_stop=True),
        note("Auto reload is optional. When it is on it buys more credit, so the balance is not counted as a stop.",
             ["auto_reload.detail"], [{"billing": "prepaid", "auto_reload": "on"}], no_stop=True),
        note("No configurable spend limit was found on the billing pages checked, and no alert-only budget is "
             "documented in the dataset.", ["hard_cap.behavior", "alert_only_budgets.detail"]),
    ],
}


# ---------------------------------------------------------------------------
# Reading the data files into the export


def field_text(provider: dict, path: str, where: str) -> str:
    """The text of one field of a provider entry, on one line. 'alert_only_budgets' may be prose or a mapping."""
    value = provider
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        else:
            raise data.DataError(f"{where}: the model cites '{path}', which this entry does not have")
    if isinstance(value, dict):
        raise data.DataError(f"{where}: the model cites '{path}', which is not a single statement")
    return one_line(value)


def _extract(provider: dict, key: str, spec: dict, where: str) -> dict:
    text = field_text(provider, spec["field"], where)
    matches = list(re.finditer(spec["pattern"], text))
    if len(matches) != 1:
        raise data.DataError(
            f"{where}: the model reads the figure '{key}' from {spec['field']} and expects the wording "
            f"{spec['pattern']!r} exactly once, but found it {len(matches)} times. The data changed; "
            "re-check the model in scripts/nc_wakeup.py against the data. Do not type the figure in.")
    value = float(matches[0].group(spec["index"]).replace(",", ""))
    display = format_quantity(value, spec["unit"])
    return {
        "value": int(value) if value == int(value) else value,
        "unit": spec["unit"],
        "display": display,
        "qualified": f"{spec['qualifier']} {display}".strip(),
        "label": spec["label"],
        "group": spec["group"],
        "basis": spec["basis"],
        "field": spec["field"],
        "quote": matches[0].group(0),
    }


class _Keep(dict):
    """Leave '{amount}' in place for the page to fill in; anything else unknown is an error."""
    def __missing__(self, key):
        raise KeyError(key)


def _fill(text: str, figures: dict, where: str) -> str:
    try:
        return text.format_map(_Keep({k: v["display"] for k, v in figures.items()}))
    except KeyError as exc:
        raise data.DataError(f"{where}: the model text uses a figure that is not defined: {exc}") from None


def _check_quotes(text: str, corpus: str, where: str) -> None:
    """Words inside double quotes in the model must be words the data file uses."""
    for quoted in re.findall(r'"([^"]+)"', text):
        if quoted not in corpus:
            raise data.DataError(f"{where}: the model quotes {quoted!r}, which is not in the cited data")


def _check_when(when, settings: dict, where: str) -> None:
    for case in when or []:
        for sid, wanted in case.items():
            if sid not in settings:
                raise data.DataError(f"{where}: condition names an unknown setting '{sid}'")
            for value in ([wanted] if isinstance(wanted, str) else wanted):
                if value not in settings[sid]:
                    raise data.DataError(f"{where}: condition names an unknown option '{sid}={value}'")


def build_model(provider: dict) -> tuple[dict, dict]:
    """The figures and the filled-in model for one provider entry, checked against that entry."""
    pid = provider["id"]
    where = f"wake-up call model for '{pid}'"
    if pid not in MODELS:
        raise data.DataError(f"{where}: data/providers.yaml has this provider but scripts/nc_wakeup.py has no model for it")
    spec = MODELS[pid]
    figures = {key: _extract(provider, key, f, where) for key, f in spec["figures"].items()}
    corpus = " ".join(one_line(v if isinstance(v, str) else " ".join(str(x) for x in v.values()))
                      for v in (provider[f] for f in FIELDS))
    settings = {s["id"]: {o["id"] for o in s["options"]} for s in spec["settings"]}
    amounts = {a["id"] for a in spec["amounts"]}

    def text(value: str) -> str:
        filled = _fill(value, figures, where)
        _check_quotes(filled, corpus, where)
        return filled

    def cites(paths: list[str]) -> list[str]:
        for path in paths:
            field_text(provider, path, where)
        return list(paths)

    model = {"settings": [], "amounts": [], "stops": [], "notes": []}
    for s in spec["settings"]:
        if s["default"] not in settings[s["id"]]:
            raise data.DataError(f"{where}: setting '{s['id']}' has an unknown default")
        _check_when(s["when"], settings, where)
        model["settings"].append({**s, "label": text(s["label"]),
                                  "options": [{"id": o["id"], "label": text(o["label"])} for o in s["options"]]})
    for a in spec["amounts"]:
        if a["max_figure"] and a["max_figure"] not in figures:
            raise data.DataError(f"{where}: amount '{a['id']}' has an unknown maximum")
        model["amounts"].append({
            "id": a["id"], "label": text(a["label"]), "hint": text(a["hint"]),
            "max": {"figure": a["max_figure"], "value": figures[a["max_figure"]]["value"]} if a["max_figure"] else None,
        })
    for s in spec["stops"]:
        _check_when(s["when"], settings, where)
        for term in s["ceiling"]:
            (kind, key), = term.items()
            if key not in (amounts if kind == "amount" else figures) or kind not in ("amount", "figure"):
                raise data.DataError(f"{where}: stop '{s['id']}' adds up an unknown {kind} '{key}'")
        over = dict(s["overshoot"])
        over["text"] = text(over["text"])
        if over["kind"] == "lag":
            fig = figures.get(over["figure"])
            if not fig or fig["unit"] not in ("minutes", "hours") or fig["basis"] != over["basis"]:
                raise data.DataError(f"{where}: stop '{s['id']}' needs a lag figure in minutes or hours with a matching basis")
        model["stops"].append({**s, "label": text(s["label"]), "overshoot": over, "cites": cites(s["cites"]),
                               "caveats": [text(c) for c in s["caveats"]]})
    for n in spec["notes"]:
        _check_when(n["when"], settings, where)
        if n["rate_times"] and n["rate_times"] not in figures:
            raise data.DataError(f"{where}: a note multiplies the rate by an unknown figure")
        model["notes"].append({**n, "text": text(n["text"]), "cites": cites(n["cites"])})
    return figures, model


def incident_window(inc: dict) -> dict | None:
    """The reported window of an incident, read from its 'amount' text, or None when it gives none."""
    for pattern, hours in INCIDENT_WINDOWS:
        m = pattern.search(str(inc["amount"]))
        if m:
            return {"hours": hours(m), "field": "amount", "phrase": m.group(0)}
    return None


def rate_text(rate: float) -> str:
    """A rate as it is typed into the page: six decimal places, without trailing zeros."""
    return f"{rate:.6f}".rstrip("0").rstrip(".")


def build_export(providers: dict, incidents: dict) -> dict:
    """The calculator's inputs: existing fields, their sources and dates, and the model's rules."""
    out_providers = []
    for p in providers["providers"]:
        figures, model = build_model(p)
        out_providers.append({
            "id": p["id"],
            "name": p["name"],
            "short_name": p["name"].split(" (")[0],
            "last_verified": str(p["last_verified"]),
            "data": {f: p[f] for f in FIELDS},
            "sources": [{"title": s["title"], "url": s["url"],
                         "accessed": data.source_accessed(s, p["last_verified"], p["id"]).isoformat()}
                        for s in p["sources"]],
            "figures": figures,
            "model": model,
        })
    extra = sorted(set(MODELS) - {p["id"] for p in providers["providers"]})
    if extra:
        raise data.DataError(f"wake-up call model: scripts/nc_wakeup.py has models for providers that are not in the data: {extra}")
    known = {inc["id"] for inc in incidents["incidents"]}
    for p in out_providers:
        for n in p["model"]["notes"]:
            if n["incident"] and n["incident"] not in known:
                raise data.DataError(f"wake-up call model for '{p['id']}': a note links incident "
                                     f"'{n['incident']}', which is not in incidents/incidents.yaml")
    out_incidents = []
    for inc in incidents["incidents"]:
        window = incident_window(inc)
        rate = inc["amount_usd"] / window["hours"] if window else None
        out_incidents.append({
            "id": inc["id"],
            "provider": inc["provider"],
            "amount": inc["amount"],
            "amount_usd": inc["amount_usd"],
            "amount_note": inc.get("amount_note"),
            "date_of_incident": inc["date_of_incident"],
            "usual_monthly_spend": inc.get("usual_monthly_spend"),
            "cause": inc["cause"],
            "outcome": inc["outcome"],
            "evidence": inc["evidence"],
            "sources": [{"title": s["title"], "url": s["url"],
                         "accessed": data.source_accessed(s, None, inc["id"]).isoformat()} for s in inc["sources"]],
            "window": window,
            "rate_per_hour": rate,
            "rate_text": rate_text(rate) if rate is not None else None,
        })
    return {
        "schema_version": 1,
        "about": ("The inputs of the Wake-Up Call calculator. Everything under 'data', 'sources' and 'incidents' is "
                  "copied from data/providers.yaml and incidents/incidents.yaml. Each entry under 'figures' is a "
                  "number copied from the text of the field it names; 'quote' is the wording it was read from. "
                  "'model' holds the calculator's own rules, which are not provider facts. " + NOTICE),
        "notice": NOTICE,
        "license": "CC BY 4.0",
        "dataset_version": str(providers["dataset_version"]),
        "dataset_date": str(providers["dataset_date"]),
        "verified_on": str(providers["verified_on"]),
        "incidents_last_verified": str(incidents["last_verified"]),
        "windows_hours": list(WINDOWS),
        "compare_at_hours": COMPARE_AT,
        "providers": out_providers,
        "incidents": out_incidents,
    }


# ---------------------------------------------------------------------------
# The arithmetic. site/static/js/wake-up-call.js mirrors this section line for line.


def matches(when, choices: dict) -> bool:
    """True when a rule applies. 'when' is None (always) or a list of cases; one matching case is enough."""
    if not when:
        return True
    for case in when:
        if all(choices.get(sid) == wanted if isinstance(wanted, str) else choices.get(sid) in wanted
               for sid, wanted in case.items()):
            return True
    return False


def default_choices(provider: dict) -> dict:
    return {s["id"]: s["default"] for s in provider["model"]["settings"]}


def lag_hours(fig: dict) -> float:
    return fig["value"] / 60 if fig["unit"] == "minutes" else fig["value"]


def evaluate(provider: dict, choices: dict, amounts: dict, rate: float, hours: float) -> dict:
    """The most that could be charged after 'hours' at 'rate' dollars an hour, in this setup.

    Spend runs at the rate until a stop that is switched on applies. A stop with a known lag
    adds that time at the rate. A stop whose overshoot is unknown gives a floor: at least the
    cap, plus an amount nobody has documented, and never more than 'at_most'.
    """
    model, figures = provider["model"], provider["figures"]
    limits = {a["id"]: a["max"]["value"] for a in model["amounts"] if a["max"]}
    free = rate * hours
    active = [s for s in model["stops"] if matches(s["when"], choices)]
    missing = []
    for s in active:
        for term in s["ceiling"]:
            key = term.get("amount")
            if key and amounts.get(key) is None and key not in limits and key not in missing:
                missing.append(key)
    result = {"hours": hours, "free": free, "state": "no_stop", "amount": free, "unknown_overshoot": False,
              "at_most": free, "binding": None, "missing": missing}
    if missing:
        result.update(state="needs_amount", amount=None, at_most=None)
        return result
    if not active:
        return result
    firm, firm_stop = free, None            # the most it can be, from stops whose lag is known
    floor, floor_stop = None, None          # the lowest cap among stops whose overshoot is unknown
    for s in active:
        ceiling = 0.0
        for term in s["ceiling"]:
            if "amount" in term:
                value = amounts.get(term["amount"])
                if term["amount"] in limits:
                    # Never more than the documented maximum, and that maximum when nothing is typed.
                    value = limits[term["amount"]] if value is None else min(value, limits[term["amount"]])
                ceiling += value
            else:
                ceiling += figures[term["figure"]]["value"]
        if s["overshoot"]["kind"] == "lag":
            total = ceiling + rate * lag_hours(figures[s["overshoot"]["figure"]])
            if cents(total) < cents(firm):
                firm, firm_stop = total, s
        elif floor_stop is None or cents(ceiling) < cents(floor):
            floor, floor_stop = ceiling, s
    if floor_stop is not None and cents(floor) < cents(firm):
        result.update(state="stopped_unknown", amount=floor, unknown_overshoot=True, at_most=firm,
                      binding=floor_stop["id"])
    elif firm_stop is not None:
        result.update(state="stopped", amount=firm, at_most=firm, binding=firm_stop["id"])
    else:
        result.update(state="not_reached")
    return result


def best_single_change(provider: dict, choices: dict, amounts: dict, rate: float, hours: float = COMPARE_AT) -> dict:
    """Which one setting the visitor can change shrinks the figure at 'hours' the most.

    Only settings marked changeable and shown in the current setup are tried, one option at a
    time, everything else left as it is. Options that need an amount nobody typed are listed
    under 'needs' and not compared. Where two options give the same figure, the one with the
    lower 'at_most' wins: it puts a known limit on an overshoot that was unknown.
    """
    base = evaluate(provider, choices, amounts, rate, hours)
    out = {"base": base, "best": None, "needs": [], "tried": 0}
    if base["state"] == "needs_amount":
        return out
    for s in provider["model"]["settings"]:
        if not s["changeable"] or not matches(s["when"], choices):
            continue
        for option in s["options"]:
            if option["id"] == choices[s["id"]]:
                continue
            trial = dict(choices)
            trial[s["id"]] = option["id"]
            result = evaluate(provider, trial, amounts, rate, hours)
            out["tried"] += 1
            if result["state"] == "needs_amount":
                out["needs"].append({"setting": s["id"], "option": option["id"], "missing": result["missing"]})
                continue
            rank = _rank(result)
            if rank < _rank(base) and (out["best"] is None or rank < _rank(out["best"]["result"])):
                out["best"] = {"setting": s["id"], "option": option["id"], "result": result,
                               "saving": cents(cents(base["amount"]) - cents(result["amount"]))}
    return out


def _rank(result: dict) -> tuple[float, float]:
    """Lower is better: first the figure itself, then the most it could be once an unknown overshoot is allowed for."""
    return cents(result["amount"]), cents(result["at_most"])


# ---------------------------------------------------------------------------
# Worked examples: setups with the answers this module gives. Published beside the export so
# that the browser checks, and anyone reusing the JSON, can compare their arithmetic with it.

SAMPLE_AMOUNT = "400"        # typed into every amount box in the examples; an input, not a fact
SAMPLE_RATES = ("37.5", "1000", "0.004", "1.005")       # the last two show how small rates are worded


def figure_text(result: dict) -> str:
    """A figure as the page words it."""
    if result["state"] == "needs_amount":
        return "an amount not typed yet"
    return format_usd(result["amount"]) + (" plus an unknown overshoot" if result["unknown_overshoot"] else "")


def summary_text(provider: dict, rate: str, results: list[dict]) -> str:
    """The sentence the page announces: the rate as typed, then the figure for each window."""
    figures = "; ".join(f"{figure_text(r)} after {format_quantity(r['hours'], 'hours')}" for r in results)
    return f"{provider['short_name']} at {format_rate(rate)} an hour, in this setup: {figures}."


def comparison_text(result: dict) -> str | None:
    """One sentence that sets a figure beside the same rate with nothing stopping spend.

    None when this setup's figure is not lower than the rate times the time: nothing stops
    spend, no stop that is switched on is reached in the window, or an amount is not typed yet.
    """
    if result["amount"] is None or not cents(result["amount"]) < cents(result["free"]):
        return None
    return (f"With nothing stopping spend, {format_quantity(result['hours'], 'hours')} at this rate would be "
            f"{format_usd(result['free'])}. In this setup it is {figure_text(result)}.")


def _example(provider: dict, choices: dict, amounts: dict, rate: str, label: str) -> dict:
    values = {k: float(v) for k, v in amounts.items()}
    best = best_single_change(provider, choices, values, float(rate))
    results = [evaluate(provider, choices, values, float(rate), h) for h in WINDOWS]
    return {
        "label": label,
        "provider": provider["id"],
        "choices": choices,
        "amounts": amounts,
        "rate": rate,
        "rate_shown": format_rate(rate),
        "summary": summary_text(provider, rate, results),
        "windows": [{**_public(r), "shown": figure_text(r)} for r in results],
        "comparison": comparison_text(best["base"]),
        "best": ({"setting": best["best"]["setting"], "option": best["best"]["option"],
                  "amount": cents(best["best"]["result"]["amount"]),
                  "at_most": cents(best["best"]["result"]["at_most"]), "saving": best["best"]["saving"]}
                 if best["best"] else None),
        "not_compared": [f"{n['setting']}={n['option']}" for n in best["needs"]],
    }


def _public(result: dict) -> dict:
    return {
        "hours": result["hours"],
        "state": result["state"],
        "amount": None if result["amount"] is None else cents(result["amount"]),
        "unknown_overshoot": result["unknown_overshoot"],
        "at_most": None if result["at_most"] is None else cents(result["at_most"]),
        "binding": result["binding"],
    }


def build_examples(export: dict) -> dict:
    examples = []
    rates = list(SAMPLE_RATES) + [i["rate_text"] for i in export["incidents"] if i["rate_text"]]
    for provider in export["providers"]:
        model = provider["model"]
        filled = {a["id"]: SAMPLE_AMOUNT for a in model["amounts"]}
        base = default_choices(provider)
        setups = [("the starting setup", base)]
        for s in model["settings"]:
            for option in s["options"]:
                if option["id"] != base[s["id"]]:
                    setups.append((f"{s['id']} = {option['id']}", {**base, s["id"]: option["id"]}))
        # Every pair of options across two settings, so rules that depend on two choices are covered.
        for i, first in enumerate(model["settings"]):
            for second in model["settings"][i + 1:]:
                for a in first["options"]:
                    for b in second["options"]:
                        if a["id"] != base[first["id"]] and b["id"] != base[second["id"]]:
                            setups.append((f"{first['id']} = {a['id']}, {second['id']} = {b['id']}",
                                           {**base, first["id"]: a["id"], second["id"]: b["id"]}))
        for n, (label, choices) in enumerate(setups):
            rate = rates[n % len(rates)]
            examples.append(_example(provider, choices, filled, rate, label))
        examples.append(_example(provider, base, {}, rates[0], "the starting setup with no amounts typed"))
    return {
        "about": ("Worked examples for the Wake-Up Call calculator: a setup, the amounts and rate typed in, and "
                  "the answers. Amounts and rates here are sample inputs, not facts about any provider. " + NOTICE),
        "dataset_version": export["dataset_version"],
        "examples": examples,
    }


# ---------------------------------------------------------------------------
# The table shown on the page with JavaScript off


def table_rows(export: dict) -> list[dict]:
    """One row per provider: the status word in each field, and the figures the model reads from it."""
    rows = []
    for p in export["providers"]:
        d = p["data"]
        groups: dict[str, list[dict]] = {}
        for fig in p["figures"].values():
            groups.setdefault(fig["group"], []).append(fig)
        alerts = d["alert_only_budgets"]
        rows.append({
            "id": p["id"],
            "anchor": p["id"].replace("_", "-"),
            "name": p["short_name"],
            "last_verified": p["last_verified"],
            "cap_status": d["hard_cap"]["exists"],
            "cap_figures": groups.get("cap", []),
            "alerts_status": alerts.get("status") if isinstance(alerts, dict) else None,
            "alerts_detail": alerts["detail"] if isinstance(alerts, dict) else alerts,
            "reload_status": d["auto_reload"]["status"],
            "reload_figures": groups.get("reload", []),
            "increase_status": d["automatic_limit_increases"]["status"],
            "increase_figures": groups.get("increase", []),
            "lag_status": d["enforcement_lag"]["status"],
            "lag_figures": groups.get("lag", []),
            "display_figures": groups.get("display", []),
        })
    return rows

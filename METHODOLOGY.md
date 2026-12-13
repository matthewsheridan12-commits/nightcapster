# Methodology

This page explains how the facts in this repository are collected, dated and re-checked. If it is unclear, tell us (see [CORRECTIONS.md](CORRECTIONS.md)).

## What we publish, and what we don't

- **We publish facts, not ratings.** No letter grades, scores, stars, rankings, or "best/worst" lists, now or later. A comparative rating can mislead and can be unfair to a provider, and it is not what small organizations need to act.
- **We describe documented behavior.** The provider tables report what a provider's own documentation says about spending limits, alerts, auto-reload, automatic limit increases, enforcement delay, and how to check the setting.
- **We do not test providers' systems.** No one signs in to a provider's account for this project, and no calls are made to billing APIs. We read public documentation and public reporting only.

## Sources we accept

1. **Provider documentation** published by the provider (documentation sites, help centers, API references, official blog posts).
2. **Reputable news reporting** with a named outlet and, where the claim comes from a company or customer, a clear attribution. Where an incident's key facts come only from the affected customer's own account, we label it **self-reported**.

We do not accept anonymous forum posts, social media posts on their own, or unsourced blog posts as the basis for a fact. They can be leads. A lead becomes a fact only after we find it in one of the two accepted source types.

## Dating

- Every provider entry has a **last_verified** date: the day we compared each statement with the cited page.
- Every source link has the date it was **accessed**.
- A cell's meaning is "as of last_verified". Provider documentation changes; an old date is a warning, not a guarantee.
- The dataset has a version and a release date ([CHANGELOG.md](CHANGELOG.md)).

## Words we use for gaps

- **documented:** the provider's own page says so.
- **not documented:** we read the pages listed under the entry and found no statement either way. This is not the same as "the provider does not do this".
- **unverified:** we could not confirm this against a provider page on the verification date. Anything listed as `not_verified` should not be relied on.
- **reported:** the fact comes from news reporting, not provider documentation. The entry says which.

When two sources disagree, provider documentation wins over a forum post or secondary blog; we note the disagreement if it matters.

## What we record for each provider

For each provider (see [data/providers.yaml](data/providers.yaml)):

- whether a **hard cap** exists in the provider account, at which scope (organization, project, key, etc.), and what happens when it is reached;
- **alert-only budgets** that look like caps but only notify;
- **auto-reload / auto top-up** and its default if documented (otherwise recorded as "default not documented");
- **automatic limit or tier increases**;
- **documented enforcement delay or overshoot**;
- how to **check by hand** (the console page);
- whether an **admin or management API** can read the setting, and what credential it needs (we record this as a fact only; this project asks for no credentials);
- **sources** and **last_verified**.

The readable table, [data/providers.md](data/providers.md), is generated from the data file by [scripts/build_providers_md.py](scripts/build_providers_md.py). Edit the YAML, not the generated table.

## Incidents

An incident is included when we can fetch a named news article that reports the amount, the provider, and the cause or setting involved, and we confirm the figures in the article text. Each incident page lists what we confirmed and what we could not. We prefer roles ("a three-person agency") to names; we use a person's name only if the source article does and it is needed for clarity. Nothing in an incident page is a finding of fault by us.

Incident submissions need evidence (see [CONTRIBUTING.md](CONTRIBUTING.md)). Where figures differ between articles, we say so and record the lower figure.

## Re-verification schedule

- **Every provider: at least every 90 days**, and sooner when a provider announces a billing or limits change that we hear about.
- Each re-check updates the `last_verified` date for every statement we re-read, even if nothing changed.
- If a provider page can no longer be found, we mark the affected cells **unverified** until we find a replacement.
- Each release's changes are listed in [CHANGELOG.md](CHANGELOG.md); every correction is logged in [CORRECTIONS.md](CORRECTIONS.md).

## Wake-Up Call

[Wake-Up Call](site/templates/wake-up-call.html) is a calculator on the website. Its promise is one line: see the bill you could wake up to. You pick a provider, your setup and a spend rate, and it shows the maximum possible charge after 1 hour, 24 hours and 48 hours, at that assumed runaway or abuse spend rate, before anything in the provider's documented controls actually stops spend. It also says which single setting, among those you can change and the data covers, shrinks the 48-hour figure the most.

**Wake-Up Call is a model of documented controls, not a prediction of a real bill. It is not financial advice.** It reads documentation, and real behavior can differ from documentation.

### Where its numbers come from

- **Provider figures** are copied from the text of a named field in [data/providers.yaml](data/providers.yaml) each time the site is built. The rules of the model are in [scripts/nc_wakeup.py](scripts/nc_wakeup.py); the figures are not. If the wording in the data file changes so that a figure can no longer be found, the build stops and says which one.
- **The spend rate** is typed by you. It is an assumption, not a fact about any provider. You can start from the average rate a reported incident implies: the reported amount divided by the reported window. That is offered only for incidents whose `amount` states a window ("in 48 hours", or "in a single day", read as 24 hours). The page shows the rate as you typed it, to six decimal places at most, and shows a figure above zero but under one cent as "less than US$0.01", never as zero.
- **Cap amounts and balances** that a customer sets are typed by you.
- **Every figure on the page has a citation**: the field it rests on, the sources of that provider entry, and the date they were read. The data file does not record which source page supports which field, so a citation lists every source of the entry.
- The calculator's inputs are published on the site as JSON, generated from the data files, for anyone to download and reuse. The page works them out in your browser and sends nothing anywhere.

### The arithmetic

Spend runs at the rate until a documented stopping condition that is switched on in the chosen setup applies. Then it stops, except for a documented lag or overshoot.

- **An alerts-only budget never stops spend.** The page uses each provider's own wording from the data file.
- **A hard cap counts only when the chosen setup has it switched on**, at the scope and under the conditions the data file records. A monthly cap bounds a 48-hour window. The model treats the whole cap as unspent when the window starts, and the window as not crossing the day the cap resets.
- **A lag is added only where the data file states a figure for it.** Today that is the Google AI Studio project spend cap (about 10 minutes of overage), the Groq spend limit (a 10 to 15 minute delay in spend tracking; the longer figure is used) and the AWS Bedrock blocking budget (billing data that lags up to 24 hours). The AWS figure comes from reporting, not from AWS's own pages, and is labelled **reported** wherever it is used.
- **Where an overshoot is documented without a figure, or nothing is documented, the page says the overshoot is unknown.** The figure is shown as the cap "plus an unknown overshoot", with the most it could be inside the window. No figure is invented, and unknown is not treated as zero.
- **A display delay is not an enforcement delay.** Google's cost graphs can take up to 24 hours to update; that is not used. Two Azure delays are shown as notes and are not added to a figure: a new or changed Foundry cost control can take up to 15 minutes to apply, and Cost Management budgets, which only alert, are evaluated every 24 hours.
- **A prepaid balance counts as a stop only where the data file's own words tie spending to the balance.** Where auto-reload or auto top-up is on, the balance is refilled and is not a stop. For Google Prepay, the data file gives the maximum prepaid credits ($5,000) but does not quote Google on what happens at zero; the page marks that bound as the model's reading. For OpenAI and Anthropic the data file says nothing about a zero balance, so no balance stop is counted. OpenAI's monthly reload limit is not counted either: the data file quotes "A recharge limit is not an API usage limit."
- **An automatic tier increase is applied only when you switch that assumption on. It is off to begin with.** For Google the data file gives the conditions (Tier 2: $100 paid and 3 days since first payment; Tier 3: $1,000 paid and 30 days), so a new account cannot reach Tier 3 inside a 48-hour window. Switching the assumption on means "these conditions were already met before the window". The $250 Tier 1 figure holds only for an account that has not met those conditions, and for an account that has met them it is a floor, not a maximum: the data file records a reported case, per The Register, in which Google confirmed that usage driven by an attacker triggered an automatic raise of one developer's $250 tier (a related incident: [2026-04-gemini-12k-tier-upgrade](incidents/2026-04-gemini-12k-tier-upgrade.md)). Tier 3's cap is documented as a range, $20,000 to $100,000 a month; the top is used, and the page notes that the data file also writes the top with a plus sign. For Anthropic the data file says tiers rise over time but gives no thresholds, so a tier move is a labelled assumption too. For Fireworks AI and OpenAI the data file gives no tier amounts or rules, so nothing is applied and the page says so.
- **The single setting that helps most** is found by trying each setting you can change, one option at a time, and comparing the 48-hour figure. An account's tier and the assumptions are not counted as settings you can change. If no available setting stops or caps spend, the page says so.

### Setup choices

A choice is offered only where the data file describes it: prepaid or postpaid billing, auto-reload on or off, a hard cap on or an alerts-only budget, and automatic increases. Where the data file describes nothing, the page says it is not documented and offers no choice.

### Checked against a reported case

An automated test ([tests/test_wake_up_call.py](tests/test_wake_up_call.py)) runs the model on the incident [2026-02-gemini-82k](incidents/2026-02-gemini-82k.md) using only that incident's record and the Google provider entry. The reported $82,314.44 over 48 hours is an average of about $1,714.88 an hour. At that rate:

- **With no cap in place, Postpay and an alerts-only budget, nothing documented stops spend, and the 48-hour figure is $82,314.44.** This is the setup that matches the reported case. It does not show that this is what happened: the incident page records that a hard cap was either not in place or not enforced, and that the article does not say which.
- **Prepay with auto-reload off cannot reach it.** The documented maximum of prepaid credits is $5,000.
- **A Tier 1 cap of $250 with no automatic upgrade cannot reach it.** The figure is $250 plus an unknown overshoot, because the data file gives no delay figure for the tier cap. Adding the only lag figure the data file gives for Google, about 10 minutes, which is documented for the AI Studio project cap, gives $535.81. Lag does not explain the bill.
- **A capped setup with automatic upgrades reaches it only with assumptions the sources do not state.** With no assumption switched on, no upgrade applies. Assuming Tier 2's conditions were already met gives $2,000 plus an unknown overshoot. Assuming Tier 3's conditions were already met gives $82,314.44 only if the account's Tier 3 cap was above that amount; at the bottom of the documented range, $20,000, spend would have stopped far below it. The article does not give the account's tier, its age or its cap. The test records this as a gap, not as an explanation.

If a later change to the data means these results no longer follow from sourced inputs, the test fails and says why. Its constants are never adjusted to make it pass.

### Limits of the model

- The rate is constant, and one provider is modelled at a time. Real abuse comes in bursts.
- The model covers the controls in the data file. A control the data file does not record is not counted, which makes the figures a worst case under what is documented, not a forecast.
- Taxes, credits, discounts, refunds and waivers are left out.
- Nothing here is financial advice.

## The $51 Self-Check

The [$51 Self-Check](site/templates/self-check.html) is a page on the website built around one question: if my AI spending limit is $50, what happens when I try to spend $51? You pick a provider and answer four questions about your own settings. For each question the page shows one of three results, the reason, and what the data file says, with its sources and the date it was checked.

**It is a self-check of your settings against published documentation, not a test of the provider.** It reads documentation and tests nothing. No one signs in to a provider, no key is asked for, no request is sent to any provider and nothing is charged. Everything is worked out in your browser, and nothing you choose is sent anywhere or saved.

Amounts are in US dollars. If your account bills in another currency, read $50 as your own limit and $51 as just over it. Our facts come from each provider's English-language docs and may not cover regional differences.

### The three results

- **Confirmed** means your answer matches a protection the documentation describes. It means "matches the documentation", not "your account was checked": we have not looked at your account.
- **At risk** means your answer describes a setup that, according to the documentation, does not stop spending at a limit you chose.
- **Unknown or not verifiable** means the documentation we have does not let us say, or you answered that you are not sure. A field that is absent or recorded as "not documented" always gives this result. Not documented does not mean the provider lacks the feature.

There is no overall result and nothing is added up: each check stands on its own.

### The four checks and their rules

Each check reads only the status words of the fields named here, in [data/providers.yaml](data/providers.yaml). Anything not listed gives Unknown or not verifiable. The rules are written once, in [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py), and worked out for every provider and every answer when the site is built. The page only looks them up.

1. **Spending limit** (reads `hard_cap.exists` and `alert_only_budgets`). A hard limit is Confirmed only where the hard cap's status is `yes`; with conditions, not documented, unverified or missing, it is Unknown. An alert that only notifies is At risk where the data records alert-only budgets (written as plain text, or with status `documented`), and Unknown where that is not documented, unverified or missing. "Nothing set" is At risk: you have not set a limit of your own, and the page quotes what the data records about the provider's limits, including any default.
2. **Auto-reload** (reads `auto_reload.status`). Where the data records auto-reload as a setting (`on_by_default_in_prepaid_setup`, `optional` or `optional_default_not_documented`), "on" is At risk, because a refilled balance is not a spending limit, and "off" is Confirmed. Where it is `not_documented`, `not_applicable` or missing, every answer is Unknown.
3. **Automatic increases** (reads `automatic_limit_increases.status`). Where increases are `documented`, "it can rise" is At risk and the other answers are Unknown. Where they are partly documented, not documented or missing, every answer is Unknown. This check never gives Confirmed.
4. **Room for a delay** (reads `enforcement_lag.status`). Where a delay or overshoot is `documented` or `reported`, leaving room is Confirmed and leaving none is At risk. Where the status is `reported`, the page says the delay comes from news reporting, not the provider's own pages. Where it is not documented, unverified or missing, every answer is Unknown.

"Not sure" is Unknown for every check.

### Where the words come from

Every sentence on the page that quotes a provider is copied from the data file, word for word, with line breaks and runs of spaces collapsed. The fixed sentences that explain a result name no provider and hold no figures or dates. Each result lists every source of the provider's entry and its read date, because the data file does not record which source page supports which field.

The page reads documentation, and real behavior can differ from documentation. Independent tests of real provider behavior are planned. No date is promised.

## Limits of this work

- We read documentation; real behavior can differ, and several incidents here involve limits that did not behave as customers expected. That is why the checklist asks you to use more than one layer of protection.
- The dataset covers a fixed list of providers in v0.1 and is not complete. Absence of a provider means we have not covered it yet, not that it is safe or unsafe.
- This project is independent and is not affiliated with any provider. Nothing here is legal, financial, or security advice.

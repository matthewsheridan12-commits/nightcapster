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

## Limits of this work

- We read documentation; real behavior can differ, and several incidents here involve limits that did not behave as customers expected. That is why the checklist asks you to use more than one layer of protection.
- The dataset covers a fixed list of providers in v0.1 and is not complete. Absence of a provider means we have not covered it yet, not that it is safe or unsafe.
- This project is independent and is not affiliated with any provider. Nothing here is legal, financial, or security advice.

# Contributing

Thank you for helping. Everything here must be sourced and dated, so most contributions are small: a link, a quote, a date.

Please read the [Code of Conduct](CODE_OF_CONDUCT.md) first. Never include API keys, passwords, card numbers, or account identifiers in an issue, pull request, or screenshot.

Found a security vulnerability? Report it privately as described in [SECURITY.md](SECURITY.md), not as a public issue.

## Ways to help

1. **Report a mistake or something out of date:** use the "Correction" issue template (see [CORRECTIONS.md](CORRECTIONS.md)).
2. **Re-verify a provider:** open the provider's cited pages, compare each statement, and open a pull request that updates `data/providers.yaml` and the `last_verified` date. Then run `python3 scripts/build_providers_md.py` and commit the regenerated `data/providers.md`.
3. **Submit an incident:** use the template below.
4. **Add a provider:** copy an existing entry in `data/providers.yaml`, fill every field, mark anything you cannot confirm as `not_documented` or list it under `not_verified`, and cite provider pages.
5. **Improve the plain-English wording** of the README or checklist. Clear beats clever.

## What counts as evidence

**For a provider fact:** a link to the provider's own documentation page (not a screenshot of an account), plus the date you read it. A short quote helps. A forum post is a lead, not evidence.

**For an incident:** a link to a named news outlet article (or similar reputable report) that states the provider, amount and cause or setting. We need to be able to fetch it. Please also tell us which parts are the affected customer's own account rather than confirmed by the outlet. We do not accept anonymous posts on their own. We prefer roles to personal names.

We do not need, and you should not send, private account details.

## Incident submission template

Copy this into an issue ("Incident" template) or a pull request that adds a file under `incidents/` and an entry in `incidents/incidents.yaml`.

```
Title (one line, no personal names):
Provider and product (for example "Google, Gemini API"):
Reported amount and currency, exactly as the source states it:
Time period of the charges (as reported):
Date the incident was reported:
Who was affected (role or type, such as "three-person agency"):
Cause or setting involved, as reported (quote the source if you can):
Outcome, if reported (refund, waiver, unresolved, not stated):
Source link(s) (named outlet, fetchable):
Which facts come from the customer's own account rather than the outlet's own checking?
What did the provider say, if the source includes a provider statement?
What could not be confirmed?
Is any of this under dispute? Link:
```

## Review rules

- Maintainers fetch the source and confirm each figure before merging. If we can't confirm it, it doesn't go in.
- We may shorten, anonymize or rewrite a submission. We do not publish speculation about who is at fault.
- If a submission names a provider, the provider may reply under [CORRECTIONS.md](CORRECTIONS.md).
- By contributing you agree your contribution is licensed under this project's licenses (CC BY 4.0 for data and documentation, MIT for code; see [LICENSE](LICENSE)).

## Run the checks before you open a pull request

The same checks run automatically on every pull request.

[FEATURE_MAP.md](FEATURE_MAP.md) says where each feature lives; if your change adds, moves or removes a feature, page, route, data file, script or workflow, update the map and tick its box in the pull-request template.

```
python3 -m pip install --require-hashes -r requirements.txt -r requirements-dev.txt
python3 scripts/build_providers_md.py     # regenerate the table after editing data/providers.yaml
python3 scripts/build_site.py             # build the site into _site/
python3 -m pytest                         # data agreement, site against data, links, page weight, doc watch
```

Two more checks need Node.js 22 and a browser: `npm ci`, then `npx playwright install chromium`, then `npm test` (HTML validation and an accessibility scan of every page).

Website text that states a fact must come from a data file, never from a template. If you change how the doc watch cleans a page, raise `NORMALIZER_VERSION` in [scripts/doc_watch.py](scripts/doc_watch.py) so that pages are recorded again without being reported as changed. Do not edit [data/watch/](data/watch/) by hand. To try a change to the watch against the live pages, a maintainer adds the label `watch-self-test` to the pull request; that reads every page twice and writes nothing.

Dependencies are pinned. To change one, edit the matching `requirements*.in` file or `package.json` and regenerate the lock file as the comment at the top of the `.in` file says.

## No scores or grades

Please don't propose letter grades, scores, rankings or star ratings for providers. This is a deliberate rule (see [METHODOLOGY.md](METHODOLOGY.md)).

## No tools that take keys

Pull requests that add scripts or services that ask users for API keys, passwords or billing credentials will be declined. The checklist is local and credential-free by design.

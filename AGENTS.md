# AGENTS.md

NightCapster is a free, open guide to AI API spending limits and bill-shock incidents. Every fact is dated and linked to its source, and the website is generated from the data files in this repository.

These are instructions for AI coding agents working on a pull request here. People should start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Where the facts live

- Provider facts: `data/providers.yaml`, one entry per provider. Copy an existing entry for the exact shape; the build checks the required fields.
- Incidents: the index `incidents/incidents.yaml`, one page per incident in `incidents/`, and a link to each page in `incidents/README.md`. Copy an existing incident page for the layout.
- `data/providers.md` is generated from the YAML. Edit the YAML, never the generated table.
- Website text that states a fact must come from a data file, never from a template.

## Sources and dates

- Accept only the provider's own documentation or reporting by a named news outlet. Forum and social posts are leads, not sources.
- Every source has a `title`, a full `https://` `url` and an access date: `accessed: "YYYY-MM-DD"` on the source (a provider's sources may use the entry's `last_verified` instead).
- Write every date as YYYY-MM-DD. When you re-read a provider's pages, set that entry's `last_verified` to the day you actually read them. Never write a date you did not check.
- Do not guess. If a statement cannot be confirmed, mark it `not_documented` or `unverified`, or list it under `not_verified`.
- Never invent a fact, number, quote or source. No scores, grades, rankings or stars.
- For an incident, use a fetchable article from a named outlet that states the provider, the amount and the cause. Copy the amount as the source states it. If articles disagree, record the lower figure and say so. Prefer roles to personal names. The page's `Last verified` date must equal `last_verified` in `incidents/incidents.yaml`.
- `dataset_version`, `dataset_date` and `verified_on` in `data/providers.yaml` must agree with the newest release in `CHANGELOG.md` and the "Version" line in `CHECKLIST.md`. Change them together or not at all.

## Build and test

Python 3.13 is what CI uses (3.10 or newer works). Run these from the repository root:

```
python3 -m pip install --require-hashes -r requirements.txt -r requirements-dev.txt
python3 scripts/build_providers_md.py     # regenerate data/providers.md after editing data/providers.yaml
python3 scripts/build_providers_md.py --check
python3 scripts/build_site.py             # builds the site into _site/
python3 scripts/build_open_data.py --check
python3 -m pytest
```

For the HTML and accessibility checks, which need Node.js 22: `npm ci`, then `npx playwright install chromium`, then `npm test`.

Pull requests must pass the same checks that run in `.github/workflows/ci.yml`. Do not edit, skip or loosen an existing test to make a change pass.

## Leave these alone

- The weekly billing-docs watch: `.github/workflows/doc-watch.yml`, `scripts/doc_watch.py` and everything in `data/watch/`. The workflow writes those records; never edit them by hand.
- Dependencies are pinned. Do not hand-edit the lock files; change the matching `requirements*.in` file or `package.json` and regenerate as the comment at the top of the `.in` file says.
- Do not add analytics, cookies, scripts or fonts loaded from other sites, or anything that asks users for API keys or passwords. Never put a secret in the repository.

## Pull requests

- Keep each pull request small, and link the source for every fact you add or change.
- If you add, move or remove a feature, page, route, data file, script or workflow, update `FEATURE_MAP.md` and tick its box in the pull request template.
- Report security vulnerabilities privately as described in [SECURITY.md](SECURITY.md), not in a public issue or pull request.

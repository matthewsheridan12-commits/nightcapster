# Security

NightCapster is a static website built from the files in this repository. It has no accounts, no server code and no application API, and it never asks for API keys, passwords or billing details.

## Report a vulnerability privately

If you find a security problem, report it privately through GitHub: open the repository's Security tab and choose "Report a vulnerability", or go straight to the [private reporting form](https://github.com/matthewsheridan12-commits/nightcapster/security/advisories/new). This is the only way we take vulnerability reports.

Please do **not** open a public issue or a Correction for a vulnerability, because anyone can read those. Do not include API keys, passwords, card numbers or account details in your report.

## Scope

- the website
- the data files in `data/` and `incidents/`
- the Wake-Up Call calculator
- the workflows in `.github/workflows/`

A factual error about a provider is not a security problem. Report it as described in [CORRECTIONS.md](CORRECTIONS.md).

## Supported version

Only `main` is supported. Fixes are made there.

## What we check

- GitHub Dependabot alerts and security updates
- GitHub secret scanning with push protection
- GitHub CodeQL code scanning
- CI on every pull request (see [.github/workflows/ci.yml](.github/workflows/ci.yml))

## Privacy

No cookies, no analytics, no tracking. The checklist remembers your ticks only in your own browser, and nothing is sent anywhere. The site is hosted on GitHub Pages, which keeps its own server logs under [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).

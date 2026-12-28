# NightCapster

**A free, open, dated, source-linked guide to keeping AI API bills under control, written for small organizations.**


If your team, nonprofit, school, or small company uses AI services such as ChatGPT-style APIs, an unexpected bill can
arrive fast. This repository collects, in plain English:

- what each AI provider's own documentation says about **spending limits** (do they actually stop spending, or only send an email?),
- **real incidents** where bills ran away, each linked to the news report it comes from,
- a **checklist you can follow by hand** in each provider's settings, with nothing to install and no keys to share.

Nothing here is a score, grade, or ranking. We report facts, each with a link to the page it came from and the date we last checked it.

## Why this exists

These are reported cases, summarized in [incidents/](incidents/):

| What was reported | Amount | Provider | Source |
|---|---|---|---|
| A small startup's usual bill of about $180 a month became $82,314.44 in 48 hours after a key was stolen | $82,314.44 | Google Gemini | [The Register, 3 Mar 2026](https://www.theregister.com/2026/03/03/gemini_api_key_82314_dollar_charge/) |
| A public Maps key was used for Gemini; the founder's usual bill was under $50 a month | $10,138 | Google Gemini | [The Register, 13 May 2026](https://www.theregister.com/ai-ml/2026/05/13/google-users-fight-for-refunds-as-unauthorized-api-usage-bills-soar/5239160) |
| A developer with a $250 cap said Google's system raised the cap automatically; Google said it believed usage triggered that automatic raise | about US$12,000 | Google Gemini | same article |
| A budget of about US$7 did not stop a bill of about US$18,392 overnight | about US$18,392 | Google Cloud | [Tom's Hardware, 22 Apr 2026](https://www.tomshardware.com/tech-industry/artificial-intelligence/google-cloud-customer-wakes-up-to-usd18-000-bill-despite-usd7-budget-thanks-to-forgotten-public-api-key-attacker-put-in-60-000-requests-and-blasted-through-usd1-400-spending-cap) |
| A three-person agency's usual $10 to $15 a month became $14,000 in one day | $14,000 | AWS Bedrock | [InfoQ, 16 Jul 2026](https://www.infoq.com/news/2026/07/ai-agents-billing-guardrails/) |
| A Google Cloud developer said an overnight Vertex AI job reached C$75,951 while the first cost-anomaly alert arrived 9 hours and 42 minutes late (as reported by the account holder, covered by BlockTempo) | C$75,951 | Google Vertex AI | [BlockTempo, 5 Dec 2026](https://www.blocktempo.com/vertex-ai-gemini-alert-late-bill-google-collections-spend-caps/) |

In the Google cases, Google later reimbursed two of the customers (The Register, 15 May 2026) and a third reported that the
charge appeared to be waived (Tom's Hardware). Outcomes for the others are not known to us. These are other people's
accounts as reported; read the incident files for what we could and could not confirm.

The common thread is not that one company is careless. Several different things can go wrong, and a "budget" is often only an alert.

## What's in this repository

| Where | What it is |
|---|---|
| [CHECKLIST.md](CHECKLIST.md) | A plain-English, step-by-step list to check each provider's settings by hand before you go live. No scripts, no keys. |
| [data/providers.md](data/providers.md) | A readable table of what 14 providers document about spending limits, auto-reload, automatic limit increases, enforcement delay and how to check the setting. |
| [data/providers.yaml](data/providers.yaml) | The same facts in a data file that other tools can read. |
| [incidents/](incidents/) | One page per reported incident, plus an index file. |
| [METHODOLOGY.md](METHODOLOGY.md) | How we collect, date and re-check facts. |
| [CORRECTIONS.md](CORRECTIONS.md) | How anyone, including providers, can tell us we got something wrong, and how fast we respond. |
| [SECURITY.md](SECURITY.md) | How to report a security problem privately, and what we check. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to add an incident or fix a fact, and what evidence we need. |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each release. |
| [FEATURE_MAP.md](FEATURE_MAP.md) | Where each feature, page, data file, script and workflow lives, how to reach it, and how it is tested. |
| [site/](site/) and [scripts/build_site.py](scripts/build_site.py) | The project website. Every page is generated from the files above, so the site never says something the data files do not. |
| [scripts/nc_wakeup.py](scripts/nc_wakeup.py) and [site/static/js/wake-up-call.js](site/static/js/wake-up-call.js) | Wake-Up Call, a calculator page on the website: the maximum possible charge after 1, 24 and 48 hours at a spend rate you choose, before a provider's documented controls stop spend. Its figures are read from the data file, never typed in. A model, not a prediction, and not financial advice. |
| [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py) and [site/static/js/self-check.js](site/static/js/self-check.js) | The $51 Self-Check, a page on the website: answer four questions about your own settings and see, check by check, whether they match what the provider's documentation says, with the data file's own words and sources. A self-check, not a test of the provider. |
| [scripts/doc_watch.py](scripts/doc_watch.py) and [data/watch/](data/watch/) | A weekly check that the cited source pages have not changed or disappeared. It opens an issue for a person to look; it never edits the facts. |

## How to use the checklist (no technical skills needed)

1. Open [CHECKLIST.md](CHECKLIST.md) and find the section for each AI service your organization uses.
2. Sign in to that service the normal way, with an account that is allowed to see billing settings. Ask whoever owns the account if you don't have access.
3. Go through the boxes. Each one says what to look for and where to click.
4. Take a screenshot of each setting. Save them in a shared folder with the date. If something goes wrong later, you can show what was set.
5. Write down who gets the alert emails, and check that the address still works.
6. Repeat every few months, and any time someone new gets access or you add a new AI service.

**Never paste an API key, password or card number into this repository, an issue, or a screenshot you share.** The checklist never asks for one.

## How we handle facts

- Every fact has a **source link** and a **last verified date**.
- We use two kinds of sources only: the provider's own documentation, and reputable news reporting.
- If we could not confirm something, the file says **unverified** or **not documented**. "Not documented" means we looked at the pages listed and found no statement. It does not mean the provider lacks the feature.
- We do not publish letter grades, scores, stars, or "best/worst" lists.

## The website and the weekly doc watch

The website is built from the files in this repository. Change a data file and the site changes with it; nothing on a page is typed twice.

To build it on your own computer (Python 3.10 or newer; the automated checks use 3.13):

```
python3 -m pip install --require-hashes -r requirements.txt
python3 scripts/build_site.py        # writes the site to _site/
python3 -m http.server --directory _site
```

The build stops with a plain message if two files disagree, if a source has no access date, or if [data/providers.md](data/providers.md) is out of date. [CONTRIBUTING.md](CONTRIBUTING.md) says how to run the full set of checks.

The address of the site is one value, `base_url`, in [site/config.yaml](site/config.yaml).

Once a week, [the doc watch](data/watch/README.md) reads every source page cited in the data files and compares it with what it recorded before. If a page changed, a link broke, or an entry was last verified more than 90 days ago, it opens an issue so that a person can re-check the entry. It uses no API key and no paid service, and it never changes a fact itself.

The site also has a page called [Wake-Up Call](site/templates/wake-up-call.html): see the bill you could wake up to. You pick a provider, your setup and a spend rate, and it shows the maximum possible charge after 1 hour, 24 hours and 48 hours before anything in the provider's documented controls stops spend, and which single setting shrinks the 48-hour figure the most. Every figure has a citation, and where the data gives no figure the page says unknown. It is a model of documented controls, not a prediction of a real bill, and not financial advice; [METHODOLOGY.md](METHODOLOGY.md#wake-up-call) explains how it works. The build also writes the calculator's inputs to `data/wake-up-call.json` on the site, free to download and reuse.

The [$51 Self-Check](site/templates/self-check.html) page asks what happens at $51 when your AI spending limit is $50: you answer four questions about your own settings, and each check shows Confirmed, At risk or Unknown or not verifiable, quoting the data file and its sources ([METHODOLOGY.md](METHODOLOGY.md#the-51-self-check) explains the rules).

The build also publishes the provider facts and the incident index as JSON on the site, `data/providers.json` and `data/incidents.json`, with the same field names and values as the data files, for people and tools that want to read them directly. An `llms.txt` file at the site root points AI assistants to the guide pages and these files.

The site sets no cookies, loads nothing from other sites and sends nothing anywhere. The checklist page remembers your ticks in your own browser only. Wake-Up Call works everything out in your browser and saves nothing.

### Security

To report a security problem, use GitHub's private vulnerability reporting, not a public issue. The [security policy](SECURITY.md) says how, and lists what we check: GitHub's Dependabot alerts, secret scanning and CodeQL code scanning, and CI on every pull request.

No cookies, no analytics, no tracking. The checklist remembers your ticks only in your own browser, and nothing is sent anywhere. The site is hosted on GitHub Pages, which keeps its own server logs under [GitHub's privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement).

## Correct us

If something is wrong, out of date, or unfair, tell us. Providers are welcome to submit corrections. See [CORRECTIONS.md](CORRECTIONS.md). Corrections and our responses are logged publicly.

## Licenses

- **Data and documentation** (everything except code): [Creative Commons Attribution 4.0 (CC BY 4.0)](LICENSES/CC-BY-4.0.txt). Reuse it freely, including commercially, with credit and a link to the license.
- **Code** (the scripts in [scripts/](scripts/), the website templates, styles and scripts in [site/](site/), the tests in [tests/](tests/), and any code added later): [MIT License](LICENSES/MIT.txt).

The [LICENSE](LICENSE) file explains which applies where.

## Not affiliated, not advice

This project is independent. It is not affiliated with, endorsed by, or sponsored by OpenAI, Anthropic, Google, xAI, Perplexity,
OpenRouter, Microsoft, Amazon, Mistral, Groq, DeepSeek, Together AI, Fireworks AI, Replicate, or any other company named here.
Company and product names are used only to identify them. Logos are not used.

NightCapster is a personal project by Matthew James Sheridan. He is also a co-founder of AI Guidant, a small business that builds apps on several of the providers listed here; working out their spending limits for his own apps is what started this guide. NightCapster recommends no products, including his own. NightCapster itself takes no money from any provider. If AI Guidant receives credits or support from a provider listed here, it is noted on that provider's entry.

This is **not legal, financial, security or professional advice**. Provider settings and prices change often; always check the
provider's current page and your own account. The information is provided as is, with no warranty. Spending limits can fail or lag, as the
incident files show, so use more than one layer of protection.

Did this help you or your business? [Please let me know](https://github.com/matthewsheridan12-commits/nightcapster/issues/new?template=helped-me.yml).

## Code of conduct

Be kind and be accurate. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

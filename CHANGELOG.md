# Changelog

All notable changes are listed here, newest first. Dates are release dates. Provider facts carry their own `last_verified` dates in [data/providers.yaml](data/providers.yaml).

This project uses simple versioning: the first number changes when the data format changes in a way that could break tools reading it; the second when we add providers, incidents or sections; the third for corrections and wording.

## [0.1.0] - 2026-12-12

First public release.

### Added
- The [$51 Self-Check](site/templates/self-check.html), a page on the website: if my AI spending limit is $50, what happens when I try to spend $51? Pick a provider and answer four questions about your own settings; each check shows Confirmed, At risk or Unknown or not verifiable, with the data file's own words, its sources and the date it was checked. A self-check of your settings against published documentation, not a test of the provider. Its rules are in [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py) and [METHODOLOGY.md](METHODOLOGY.md#the-51-self-check) explains them. No facts changed.
- Open data on the website: `data/providers.json` and `data/incidents.json`, JSON copies of [data/providers.yaml](data/providers.yaml) and [incidents/incidents.yaml](incidents/incidents.yaml) with the same field names and values, each with its source, dates, license and site address. A short "Download the data" note on the provider facts page and the incident library links them. An `llms.txt` file at the site root lists the guide pages, the JSON files, the method and corrections pages for AI assistants. No facts changed. [scripts/build_open_data.py](scripts/build_open_data.py) writes them, and the build stops if they are out of sync with the data files.
- Plain-English [README](README.md), [CHECKLIST.md](CHECKLIST.md) for checking spending limits by hand, [METHODOLOGY.md](METHODOLOGY.md), [CORRECTIONS.md](CORRECTIONS.md), [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- [data/providers.yaml](data/providers.yaml) and generated [data/providers.md](data/providers.md): documented spending-limit facts for 14 providers (OpenAI, Anthropic, Google Gemini / Google Cloud, xAI, Perplexity, OpenRouter, Azure OpenAI / Microsoft Foundry, AWS Bedrock, Mistral, Groq, DeepSeek, Together AI, Fireworks AI, Replicate), each with sources and a last-verified date of 2026-12-06.
- Five reported incidents in [incidents/](incidents/) with an index, [incidents.yaml](incidents/incidents.yaml).
- Generator script [scripts/build_providers_md.py](scripts/build_providers_md.py) (reads the local data file only; no keys, no network).
- Licenses: CC BY 4.0 for data and documentation; MIT for code.
- Project website generated from the data files by [scripts/build_site.py](scripts/build_site.py): provider facts, incident library, the checklist as an interactive page, this change log with an Atom feed, method and corrections.
- Weekly doc watch, [scripts/doc_watch.py](scripts/doc_watch.py): checks every cited source page for changes and broken links and flags entries due for re-verification. Its records are in [data/watch/](data/watch/README.md).
- [Wake-Up Call](site/templates/wake-up-call.html), a page on the website: pick a provider, your setup and a spend rate, and see the maximum possible charge after 1, 24 and 48 hours before the provider's documented controls stop spend, with a citation next to every figure. It is a model of documented controls, not a prediction of a real bill, and not financial advice. Its rules are in [scripts/nc_wakeup.py](scripts/nc_wakeup.py), its figures are read from [data/providers.yaml](data/providers.yaml) when the site is built, and its inputs are published on the site as JSON. [METHODOLOGY.md](METHODOLOGY.md#wake-up-call) explains the arithmetic and its limits.
- Five small fixes to the website before release. On [Wake-Up Call](site/templates/wake-up-call.html): a screen reader hears the answer once, when you pause typing, not once for each keystroke; the heading of the answer shows a focus outline after "Show the bill"; where all three figures rest on the same citations, the list is shown once under the cards, as "Where these figures come from"; and one sentence under the cards sets the 48-hour figure beside the same rate with nothing stopping spend. On the home page and in the incident library, the large US-dollar figure says "about" where the incident's own `amount` text gives that figure as approximate.
- A logo, favicons and a social-preview image: a cream letter C wearing a nightcap, on dark navy. The mark shows in the site header; every page links its icons and an `og:image` / `twitter:image` preview. The SVG sources are in [brand/](brand/), and `npm run icons` redraws the PNG and ICO files from them.
- A disclosure in the About section, saying who makes NightCapster and that it takes no money from any provider, and a "Did this help you or your business?" issue form, linked from the About section, the README and the footer of every page.
- [FEATURE_MAP.md](FEATURE_MAP.md), a map of every feature, page, data file, script and workflow and how to reach it, a pull-request template with a box to keep the map current, and a test that the map's paths exist and that it mentions every site template, workflow and issue form.
- [SECURITY.md](SECURITY.md), published on the website as a Security page and linked from every footer: how to report a vulnerability privately through GitHub, what is in scope, and what we check. A short Security note on the home page and in the README, with the privacy line: no cookies, no analytics, no tracking. [LICENSE](LICENSE) now says which code is MIT in the same words as the README.

### Known gaps
- Several cells are marked **not documented** or **unverified** on purpose. They are listed per provider under `not_verified`.
- No provider has yet reviewed its entry. Corrections are welcome (see [CORRECTIONS.md](CORRECTIONS.md)).

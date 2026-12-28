# NightCapster feature map

NightCapster is a free, static, source-linked guide to keeping AI API bills under control, written for small organizations. Every page of the website is generated from the files in this repository: the provider facts, the incident files, the checklist and the Markdown documents. The site has no accounts, no server code and no application API. It sets no cookies, loads nothing from other sites and sends nothing anywhere.

This map says where each feature lives, how to reach it and what to check when you change it. Repository paths are written as links; site routes are written in `code`, relative to the site's `base_url`. A line number is given where it helps; it points at the tree this map was written from and can drift.

## Quick index

| Feature | Route (or "repo only") | Main file |
|---|---|---|
| Home page | `` (the site root, `index.html`) | [README.md](README.md), [site/templates/home.html](site/templates/home.html) |
| Checklist | `checklist/` | [CHECKLIST.md](CHECKLIST.md), [site/static/js/checklist.js](site/static/js/checklist.js) |
| Wake-Up Call | `wake-up-call/` | [scripts/nc_wakeup.py](scripts/nc_wakeup.py), [site/static/js/wake-up-call.js](site/static/js/wake-up-call.js) |
| $51 Self-Check | `51-self-check/` | [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py), [site/templates/self-check.html](site/templates/self-check.html), [site/static/js/self-check.js](site/static/js/self-check.js) |
| Provider facts | `providers/` | [data/providers.yaml](data/providers.yaml), [site/templates/providers.html](site/templates/providers.html) |
| Incident library | `incidents/` | [incidents/incidents.yaml](incidents/incidents.yaml), [site/templates/incidents.html](site/templates/incidents.html) |
| One incident | `incidents/<id>/` | [incidents/](incidents/), [site/templates/incident.html](site/templates/incident.html) |
| What changed | `changes/` | [CHANGELOG.md](CHANGELOG.md), [data/watch/log.json](data/watch/log.json) |
| Atom feed | `feed.xml` | [site/templates/feed.xml](site/templates/feed.xml) |
| Method | `method/` | [METHODOLOGY.md](METHODOLOGY.md) |
| Corrections | `corrections/` | [CORRECTIONS.md](CORRECTIONS.md), [site/templates/_issue_forms.html](site/templates/_issue_forms.html) |
| Security | `security/` | [SECURITY.md](SECURITY.md), [site/templates/document.html](site/templates/document.html) |
| Page not found | `404.html` | [site/templates/404.html](site/templates/404.html) |
| Sitemap and robots | `sitemap.xml`, `robots.txt` | [site/templates/sitemap.xml](site/templates/sitemap.xml), [scripts/build_site.py](scripts/build_site.py) |
| Wake-Up Call data downloads | `data/wake-up-call.json`, `data/wake-up-call-examples.json` | [scripts/build_site.py](scripts/build_site.py) |
| Open data downloads | `data/providers.json`, `data/incidents.json` | [scripts/build_open_data.py](scripts/build_open_data.py) |
| llms.txt | `llms.txt` | [scripts/build_open_data.py](scripts/build_open_data.py) |
| Site build | repo only | [scripts/build_site.py](scripts/build_site.py) |
| Provider table generator | repo only | [scripts/build_providers_md.py](scripts/build_providers_md.py) |
| Weekly doc watch | repo only | [scripts/doc_watch.py](scripts/doc_watch.py), [.github/workflows/doc-watch.yml](.github/workflows/doc-watch.yml) |
| Logo and icons | repo only (shipped under `assets/`) | [brand/](brand/), [scripts/make_icons.mjs](scripts/make_icons.mjs) |
| Issue forms | repo only (linked from the site) | [.github/ISSUE_TEMPLATE/](.github/ISSUE_TEMPLATE/) |
| Automated checks | repo only | [.github/workflows/ci.yml](.github/workflows/ci.yml), [tests/](tests/) |
| Publishing | repo only | [.github/workflows/pages.yml](.github/workflows/pages.yml) |

## How to run it

These are the commands in [CONTRIBUTING.md](CONTRIBUTING.md) and [package.json](package.json). Python 3.10 or newer works; the automated checks use 3.13.

```
python3 -m pip install --require-hashes -r requirements.txt -r requirements-dev.txt
python3 scripts/build_providers_md.py     # regenerate data/providers.md after editing data/providers.yaml
python3 scripts/build_site.py             # build the site into _site/
python3 -m pytest                         # data agreement, site against data, links, page weight, doc watch, this map
```

- `python3 scripts/build_site.py --check` checks that the data files agree and writes nothing. `--out DIR` writes somewhere other than `_site/`, `--today YYYY-MM-DD` builds as if on that date, and `--watch-last-run YYYY-MM-DD` passes in the date of the newest doc watch run.
- `python3 scripts/build_providers_md.py --check` exits with an error if [data/providers.md](data/providers.md) is out of date. CI runs it.
- `python3 scripts/build_open_data.py --check` exits with an error if the built `data/providers.json` or `data/incidents.json` is out of sync with its YAML file, or if `llms.txt` is missing or has a link that does not resolve. The build itself runs the same check before it finishes.
- To look at the built site: `python3 -m http.server --directory _site` (from [README.md](README.md)).
- Browser checks need Node.js 22: `npm ci`, then `npx playwright install chromium`, then `npm test`. `npm test` runs `npm run html` (HTML validation of `_site/**/*.html`, configured in [.htmlvalidate.json](.htmlvalidate.json)) and `npm run browser` ([tests/browser/check.mjs](tests/browser/check.mjs)).
- `npm run icons` redraws the PNG and ICO files in [site/static/](site/static/) from the SVG sources in [brand/](brand/).

## Rules for anyone changing this repository

- Facts stay sourced and dated. Every provider fact and incident has a source link and an access or last-verified date; the build stops if one is missing.
- Website text that states a fact comes from a data file, never from a template. [tests/test_build.py](tests/test_build.py) checks that templates hold no figures.
- Never add scripts or services that ask for API keys, passwords or billing credentials.
- No scores, grades, stars or rankings of providers.
- Do not edit [data/providers.md](data/providers.md) by hand: edit [data/providers.yaml](data/providers.yaml) and run `python3 scripts/build_providers_md.py`. Do not edit [data/watch/](data/watch/) by hand.
- If you change how the doc watch cleans a page, raise `NORMALIZER_VERSION` in [scripts/doc_watch.py](scripts/doc_watch.py) (line 46), so pages are recorded again without being reported as changed.
- Pull requests that add, move or remove a feature, page, route, data file, script or workflow must update this map. See "Keep it current" at the end.

## Things that do not exist

So that nobody thinks they were skipped: NightCapster has **no** sign-in or accounts, no paid plans or billing checkout, no application API, no server-side code, no service worker or web app manifest, no cookies, no analytics, no site forms that post anywhere, and no loads from other origins. Every page has a Content-Security-Policy in [site/templates/base.html](site/templates/base.html) (line 8) that allows only the site's own files. [tests/test_site.py](tests/test_site.py) checks these promises on the built site.

Every section below has "Who can use it: anyone; there are no accounts" and "API: none" unless it says otherwise.

---

## Home page

- **What it does:** States the one-sentence promise, shows the three largest reported incidents, shows a one-minute demo video, introduces Wake-Up Call and the checklist, lists the providers, and carries the "How we handle facts" section with the README's "Security" note under it, and the "Not affiliated, not advice" (About) section.
- **How to reach it:** The site root, or the site name in the header of any page.
- **Web files:** [site/templates/home.html](site/templates/home.html); built by `build_home` in [scripts/build_site.py](scripts/build_site.py) (line 320). The About section is at `#about`. The demo video section (`#demo`, class `home-video`) sits directly after the hero, above the incident cards and plays files from [site/static/video/](site/static/video/), which the build copies to `assets/video/`: [nightcapster-demo.mp4](site/static/video/nightcapster-demo.mp4), [poster.jpg](site/static/video/poster.jpg), English captions in [captions.vtt](site/static/video/captions.vtt) (on by default) and a plain-text [transcript.txt](site/static/video/transcript.txt) linked under the video. The note under the video (`.demo-note`) also has a visible "Download the video" link to the MP4; the fallback link inside `<video>` stays for browsers that cannot play it. Native controls only, `preload="none"`, no autoplay, no script. Its styles are the `.demo-video` and `.demo-note` classes in [site/static/css/site.css](site/static/css/site.css). The Content-Security-Policy in [site/templates/base.html](site/templates/base.html) has `media-src 'self'` for it.
- **Data / storage:** Reads [README.md](README.md): the first paragraph must be the promise in bold, and the sections "How we handle facts" and "Not affiliated, not advice" must exist, as must a `### Security` subsection at the end of "The website and the weekly doc watch", or the build stops. The Security note is shown at `#security`, under the facts list. Two glossary definitions come from the "Words used here" section of [CHECKLIST.md](CHECKLIST.md). Incidents and providers come from the data files.
- **Tests:** [tests/test_build.py](tests/test_build.py) (largest incidents, version and dates, the About disclosure word for word, the "Did this help you?" link, the Security note and its link to `security/`), [tests/test_data.py](tests/test_data.py) (missing README section fails), [tests/test_video.py](tests/test_video.py) (one video with controls, `preload="none"`, `playsinline` and a poster, no autoplay or loop; English captions on by default; placed directly after the hero, with the home page sections in a fixed order; the transcript resolves; exactly one visible "Download the video" link to the MP4 in the note under the video, with the fallback link still inside `<video>`; the policy has `media-src 'self'`), [tests/browser/check.mjs](tests/browser/check.mjs) (captions load, the MP4 is not fetched before play, no request to another site, the controls can be reached with the keyboard; the visible "Download the video" link can be reached with Tab and shows a visible focus outline at desktop, phone and narrow widths in light and dark; the video section follows the hero and starts within one and a half screens of the top at desktop and phone width, and its poster loads).
- **Gotchas:** Editing the README's bold first paragraph or renaming those two sections, or the `### Security` subsection, changes or breaks the home page. The About wording is checked word for word. [tests/test_site.py](tests/test_site.py) allows `<video>` only on the home page, and only with `controls` and `preload="none"` and without `autoplay` or `loop`; `<iframe>`, `<embed>`, `<object>` and `<audio>` stay banned everywhere. The page-weight check leaves out the video file of a `preload="none"` video, because it is fetched only on play, but counts its poster and captions. Size the video with CSS, not `width` or `height` attributes: a four-digit number starting 19 or 20 in a template fails the no-figures test.

## Checklist

- **What it does:** The step-by-step list from [CHECKLIST.md](CHECKLIST.md) as a page with tick boxes, a progress count, a way to hide services you do not use, reset and undo, and print.
- **How to reach it:** `checklist/`; "Checklist" in the header; "Do the checklist tonight" on the home page.
- **Web files:** [site/templates/checklist.html](site/templates/checklist.html); built by `build_checklist` in [scripts/build_site.py](scripts/build_site.py) (line 280); [site/static/js/checklist.js](site/static/js/checklist.js); Markdown rendering in [scripts/nc_markdown.py](scripts/nc_markdown.py).
- **Data / storage:** Ticks and hidden services are kept in `localStorage` under the key `nightcapster.checklist.v1` ([site/static/js/checklist.js](site/static/js/checklist.js) line 7), on the visitor's device only. Nothing is sent anywhere. Without JavaScript the page still reads; ticks are then not saved.
- **Tests:** [tests/test_build.py](tests/test_build.py) (a box for every item; ids do not move when an item is added), [tests/test_data.py](tests/test_data.py) (checklist version must match the data), [tests/browser/check.mjs](tests/browser/check.mjs) (ticks are remembered in this browser only).
- **Gotchas:** The build needs at least one `- [ ]` item and the sections "Do this for every provider you use", "Words used here" and "Provider sections". Provider sub-sections are matched to provider cards by their first word; two sub-sections starting with the same word stop the build.

## Wake-Up Call

- **What it does:** You pick a provider, your setup and a spend rate; the page shows the most the provider could charge after 1, 24 and 48 hours before its documented controls stop spend, with a citation beside each figure. A model of documented controls, not a prediction and not financial advice.
- **How to reach it:** `wake-up-call/`; "Wake-Up Call" in the header; "Open Wake-Up Call" on the home page.
- **Web files:** [site/templates/wake-up-call.html](site/templates/wake-up-call.html); built by `build_wake_up_call` in [scripts/build_site.py](scripts/build_site.py) (line 411); the rules in [scripts/nc_wakeup.py](scripts/nc_wakeup.py); the browser arithmetic in [site/static/js/wake-up-call.js](site/static/js/wake-up-call.js), which mirrors the Python model.
- **Data / storage:** Figures are read from [data/providers.yaml](data/providers.yaml) and [incidents/incidents.yaml](incidents/incidents.yaml) at build time. The build writes `data/wake-up-call.json`, `data/wake-up-call-examples.json` and `assets/js/wake-up-call-data.js` into the site; the page loads the `.js` file (same content as the JSON) and never requests the JSON. The two JSON files are linked from the page as free downloads. The script saves nothing and uses no `localStorage`.
- **Tests:** [tests/test_wake_up_call.py](tests/test_wake_up_call.py), and [tests/browser/check.mjs](tests/browser/check.mjs), which checks the browser gives the figures the build worked out.
- **Gotchas:** A change to the arithmetic must be made in both [scripts/nc_wakeup.py](scripts/nc_wakeup.py) and [site/static/js/wake-up-call.js](site/static/js/wake-up-call.js). Where the data has no figure the page says unknown. [METHODOLOGY.md](METHODOLOGY.md#wake-up-call) explains the method.

## $51 Self-Check

- **What it does:** Built around one question: if my AI spending limit is $50, what happens when I try to spend $51? You pick a provider and answer four questions about your own settings (spending limit, auto-reload, automatic increases, room for a delay). Each check shows one of three results, "Confirmed", "At risk" or "Unknown or not verifiable", with your answer, the reason, the data file's own words, the provider's last-verified date, every source of the entry with its read date, and what to change. Then the provider's "Where to check these settings by hand" lines. A self-check of your answers against published documentation, not a test of the provider: no keys, no calls to providers, no charges. No overall result, count or score.
- **How to reach it:** `51-self-check/`; "Open the $51 Self-Check" in the Wake-Up Call band on the home page. Not in the header.
- **Who can use it:** anyone; there are no accounts.
- **Web files:** [site/templates/self-check.html](site/templates/self-check.html); built by `build_self_check` in [scripts/build_site.py](scripts/build_site.py) (line 455); the rules in [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py) (`check_verdict` line 351, `evaluate` line 364, `build_export` line 445); [site/static/js/self-check.js](site/static/js/self-check.js) only looks verdicts up and builds the report with `createElement` and `textContent`. The home page link is in [site/templates/home.html](site/templates/home.html) (lines 47 and 48).
- **API:** none.
- **Data / storage:** Reads [data/providers.yaml](data/providers.yaml) at build time. The build writes `assets/js/self-check-data.js` (`window.NIGHTCAPSTER_SELF_CHECK`): the checks, the three results and their meanings, the fixed reasons and steps, and for each provider the quoted texts, sources with read dates, `verify_by_hand` lines, `last_verified` and the verdict for every answer of every check. No JSON download. The script stores nothing (no `localStorage`, `sessionStorage`, cookies or address-bar parameters) and makes no requests. The page needs the "The $51 Self-Check" section of [METHODOLOGY.md](METHODOLOGY.md#the-51-self-check), or the build stops.
- **Tests:** [tests/test_self_check.py](tests/test_self_check.py) (every row of the rule tables on small made-up entries, every real provider against a separate lookup, quoted text, dates and sources for every provider and answer, the page's notices and wording, the select and the form), [tests/browser/check.mjs](tests/browser/check.mjs) (each answer shows the state the build holds, for every provider; changing an answer hides the report; focus moves to the results heading; nothing stored, no requests to other sites; the page without JavaScript).
- **Gotchas:** There is one set of rules, in Python; do not add verdict logic to the script. The "$50" and "$51" are `LIMIT` and `OVER` in [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py), because a template may not hold a typed amount. The fixed sentences may not name a provider or hold a digit, a dollar sign or a date; a test checks. A status word the rules do not list gives "Unknown or not verifiable", never an error.

## Provider facts

- **What it does:** One card per provider (14 today) saying what the provider's own documentation says about hard caps, alert-only budgets, auto-reload, automatic limit increases, enforcement lag and whether an admin API can read the setting, with sources, the last-verified date, a "re-verification due" badge, and what the doc watch knows about the sources.
- **How to reach it:** `providers/`; "Provider facts" in the header; the provider list on the home page links to `providers/#<provider>`.
- **Web files:** [site/templates/providers.html](site/templates/providers.html), [site/templates/_sources.html](site/templates/_sources.html), [site/templates/_watch.html](site/templates/_watch.html); built by `build_providers` in [scripts/build_site.py](scripts/build_site.py) (line 354); [site/static/js/providers.js](site/static/js/providers.js) adds a name filter and a hard-cap filter.
- **Data / storage:** [data/providers.yaml](data/providers.yaml); status words and labels from [scripts/build_providers_md.py](scripts/build_providers_md.py); "Words we use for gaps" from [METHODOLOGY.md](METHODOLOGY.md). The badge uses `stale_after_days` (90) in [site/config.yaml](site/config.yaml). [site/static/js/providers.js](site/static/js/providers.js) stores nothing and makes no requests.
- **Tests:** [tests/test_build.py](tests/test_build.py) (each card matches the data, file order, no scores, badge follows the date), [tests/test_data.py](tests/test_data.py).
- **Gotchas:** The page works without JavaScript; the filters are an extra. An unknown status word stops the build.

## Incident library and incident pages

- **What it does:** A list of reported runaway bills, newest report first, and one page per incident with the amount, dates, cause, outcome, evidence type and sources.
- **How to reach it:** `incidents/`; "Incidents" in the header; "All … incidents, with sources" and "Read this incident" on the home page. Incident pages today:
  - `incidents/2026-02-gemini-82k/`
  - `incidents/2026-03-gemini-10k-maps-key/`
  - `incidents/2026-04-gemini-12k-tier-upgrade/`
  - `incidents/2026-04-google-cloud-18k-cloud-run/`
  - `incidents/2026-07-bedrock-14k-day/`
  - `incidents/2026-09-vertex-ai-76k-late-alert/`
- **Web files:** [site/templates/incidents.html](site/templates/incidents.html), [site/templates/incident.html](site/templates/incident.html), [site/templates/_sources.html](site/templates/_sources.html), [site/templates/_watch.html](site/templates/_watch.html); built by `build_incidents` in [scripts/build_site.py](scripts/build_site.py) (line 380).
- **Data / storage:** [incidents/incidents.yaml](incidents/incidents.yaml) (the index), one Markdown file per incident in [incidents/](incidents/), and the intro paragraph of [incidents/README.md](incidents/README.md).
- **Tests:** [tests/test_build.py](tests/test_build.py) (each page matches the data, the library lists every incident, "about" follows the amount text), [tests/test_data.py](tests/test_data.py) (file must match the index, must be in the index page, a missing file fails).
- **Gotchas:** An incident must be in `incidents.yaml`, have its own file, and be listed in [incidents/README.md](incidents/README.md), or the build stops. The large figure says "about" only when the incident's own `amount` text says so.

## What changed and the Atom feed

- **What it does:** A dated log that merges the releases in [CHANGELOG.md](CHANGELOG.md) with the source-page changes the doc watch found. The same items are published as an Atom feed.
- **How to reach it:** `changes/`; "What changed" in the header. The feed is `feed.xml`, linked as "Atom feed" in every footer and from every page's `<head>`.
- **Web files:** [site/templates/changes.html](site/templates/changes.html), [site/templates/feed.xml](site/templates/feed.xml); built by `build_changes` (line 449) and `build_extras` (line 522) in [scripts/build_site.py](scripts/build_site.py).
- **Data / storage:** [CHANGELOG.md](CHANGELOG.md) (parsed in [scripts/nc_data.py](scripts/nc_data.py)) and [data/watch/log.json](data/watch/log.json).
- **Tests:** [tests/test_build.py](tests/test_build.py) (changes page and feed; watch records show on the site; "no watch run" said plainly), [tests/test_data.py](tests/test_data.py) (the changelog must match the data).
- **Gotchas:** The newest release heading in the changelog must agree with `dataset_version` and `dataset_date` in [data/providers.yaml](data/providers.yaml).

## Method and Corrections

- **What it does:** Renders [METHODOLOGY.md](METHODOLOGY.md) and [CORRECTIONS.md](CORRECTIONS.md) as pages with a table of contents.
- **How to reach it:** `method/` ("Method" in the header) and `corrections/` ("Corrections" in the header, and "Report an error" in every footer).
- **Web files:** [site/templates/document.html](site/templates/document.html), [site/templates/_issue_forms.html](site/templates/_issue_forms.html); built by `build_documents` in [scripts/build_site.py](scripts/build_site.py) (line 485).
- **Data / storage:** The Markdown files themselves. On the corrections page, the block between `<!-- site:issue-forms-start -->` and `<!-- site:issue-forms-end -->` in [CORRECTIONS.md](CORRECTIONS.md) is replaced by a list of issue forms.
- **Tests:** [tests/test_build.py](tests/test_build.py) (method and corrections are rendered; the "Did this help you?" form is not in the corrections list).
- **Gotchas:** The corrections-page form list is built only from the Markdown forms (`*.md` with front matter) in [.github/ISSUE_TEMPLATE/](.github/ISSUE_TEMPLATE/) by `issue_forms` (line 505). The YAML form [helped-me.yml](.github/ISSUE_TEMPLATE/helped-me.yml) is deliberately not in that list; it is linked from the footer and the About section instead. That is not a missing form.

## Security

- **What it does:** Renders [SECURITY.md](SECURITY.md) as a page with a table of contents: how to report a vulnerability privately through GitHub's "Report a vulnerability" form, what is in scope, the supported version, what we check, and the privacy line.
- **How to reach it:** `security/`; "Security" in every footer; the link in the Security note on the home page and in [README.md](README.md). Not in the header.
- **Web files:** [site/templates/document.html](site/templates/document.html); built by `build_documents` in [scripts/build_site.py](scripts/build_site.py) (line 485). A Markdown link to `SECURITY.md` becomes a link to `security/` through the `pages` map in `Site.__init__` (line 119).
- **Data / storage:** [SECURITY.md](SECURITY.md) itself.
- **Tests:** [tests/test_build.py](tests/test_build.py) (the page is built with every `##` heading of the file; the home page has the Security note and links to `security/`), [tests/test_site.py](tests/test_site.py) (no email addresses; no analytics markers in any built file).
- **Gotchas:** Vulnerability reports go only through GitHub private vulnerability reporting on `repo_url`. Never add an email address: [tests/test_site.py](tests/test_site.py) fails on any `mailto:` or address in the built site, and this file is built into it.

## Open data downloads and llms.txt

- **What it does:** Publishes the provider facts and the incident index as JSON for people and tools, and a short `llms.txt` guide for AI assistants in the llmstxt.org format. Each JSON file holds the whole YAML file unchanged under `contents`, plus a wrapper: dataset name, source file path, the dataset version and dates (providers) or last-verified date (incidents), the data license as LICENSE states it (CC BY 4.0) with its URL, the site address from [site/config.yaml](site/config.yaml) and the file's own address. The provider facts page and the incident library each end with a short "Download the data" note linking their JSON file.
- **How to reach it:** `data/providers.json`, `data/incidents.json`, `llms.txt`. The download notes are on `providers/` and `incidents/`.
- **Web files:** [scripts/build_open_data.py](scripts/build_open_data.py), called at the end of `build` in [scripts/build_site.py](scripts/build_site.py); the notes are in [site/templates/providers.html](site/templates/providers.html) and [site/templates/incidents.html](site/templates/incidents.html). `llms.txt` links the guide pages, each incident page, the three JSON files, `method/`, `corrections/` and `security/`, and takes its summary from the README's bold first paragraph.
- **Data / storage:** [data/providers.yaml](data/providers.yaml), [incidents/incidents.yaml](incidents/incidents.yaml), [README.md](README.md), [LICENSE](LICENSE), [site/config.yaml](site/config.yaml). Nothing is stored; the files are written on every build.
- **Tests:** [tests/test_open_data.py](tests/test_open_data.py) (each JSON matches its YAML exactly, the wrappers, the llms.txt format and its links, the download notes, and that the check fails when a JSON file or llms.txt is out of sync).
- **Gotchas:** The JSON files are generated into the built site only; do not add copies to the repository. If LICENSE changes its wording for the data license, update `DATA_LICENSE` in [scripts/build_open_data.py](scripts/build_open_data.py); a test compares the two. The incident JSON holds only what `incidents/incidents.yaml` holds, not the text of the incident pages.

## 404 page, sitemap, robots.txt and other build outputs

- **What it does:** `404.html` is shown for any unknown address and links to every header page; it carries `noindex`. `sitemap.xml` lists every page. `robots.txt` allows everything and points at the sitemap.
- **How to reach it:** Any address that does not exist; `sitemap.xml`; `robots.txt`.
- **Web files:** [site/templates/404.html](site/templates/404.html), [site/templates/sitemap.xml](site/templates/sitemap.xml); `robots.txt` is written directly by `build_extras` in [scripts/build_site.py](scripts/build_site.py) (line 522).
- **Data / storage:** Other files the build writes: `.nojekyll` (empty; lets the host serve paths that start with `_`), everything in [site/static/](site/static/) copied to `assets/`, and the Wake-Up Call files above. A `CNAME` file is written only when `base_url` in [site/config.yaml](site/config.yaml) is a custom domain; it is written today, because `base_url` is `https://nightcapster.org/`. The Pages workflow publishes with GitHub Actions, which ignores a `CNAME` file; the custom domain is set in the repository's Pages settings. `repo_url` is `https://github.com/matthewsheridan12-commits/nightcapster`. Do not add a CNAME file by hand; the build stops if one disagrees with `base_url`.
- **Tests:** [tests/test_site.py](tests/test_site.py) (404 links resolve from any address, the sitemap lists every page), [tests/test_build.py](tests/test_build.py) (custom domain comes from one value), [tests/test_data.py](tests/test_data.py) (CNAME must match config).
- **Gotchas:** The 404 page's links start from the site's root path, not relative to the page, because it can be shown at any address.

## Header navigation and footer

- **What it does:** The header shows the site name and mark, then the `NAV` list in [scripts/build_site.py](scripts/build_site.py) (line 41): Checklist (`checklist/`), Wake-Up Call (`wake-up-call/`), Provider facts (`providers/`), Incidents (`incidents/`), What changed (`changes/`), Method (`method/`), Corrections (`corrections/`). Up to 46rem wide (736px), the links sit behind a "Menu" button; the browser's own popover opens and closes it, so it needs no script. The footer gives the dataset version and dates, the independence note with a link to `#about`, the "Did this help you or your business?" link, Report an error, Security (`security/`), Atom feed, source and data, Contribute, and the licenses.
- **Web files:** [site/templates/base.html](site/templates/base.html), [site/static/css/site.css](site/static/css/site.css).
- **Tests:** [tests/test_site.py](tests/test_site.py) (basic page furniture, every internal link resolves), [tests/test_build.py](tests/test_build.py) (every footer has the "Did this help you?" link), [tests/browser/check.mjs](tests/browser/check.mjs) (the phone menu opens, closes, is announced and has room to tap).

## Data files

- [data/providers.yaml](data/providers.yaml): the provider facts, dataset version and dates. Source of truth.
- [data/providers.md](data/providers.md): a readable table generated from the YAML by [scripts/build_providers_md.py](scripts/build_providers_md.py). Never edit by hand; the build and CI stop if it is out of date.
- [incidents/](incidents/): [incidents/incidents.yaml](incidents/incidents.yaml), one Markdown file per incident, and [incidents/README.md](incidents/README.md).
- [data/watch/](data/watch/): written only by the doc watch. [data/watch/log.json](data/watch/log.json) holds the last recorded run and the change events; `data/watch/sources/` holds one hash file per source page (empty today apart from [.gitkeep](data/watch/sources/.gitkeep)); [data/watch/README.md](data/watch/README.md) explains the format.
- [site/config.yaml](site/config.yaml): `base_url`, `repo_url`, `default_branch`, `site_name`, `copyright_holder`, `stale_after_days`.

## Weekly doc watch

- **What it does:** Reads every source URL in [data/providers.yaml](data/providers.yaml) and [incidents/incidents.yaml](incidents/incidents.yaml), turns each page into plain text, and compares a hash with the one stored in [data/watch/](data/watch/). It opens issues (labels `doc-changed`, `broken-source`, `reverify-due`), lists the pages it cannot read in the run's job summary, and proposes new hashes in a pull request that touches only `data/watch/`. It never edits the facts and uses no API key.
- **How to reach it:** Repository file only. Commands: `python3 scripts/doc_watch.py run`, `issues --report FILE`, `self-test`.
- **Web files:** [scripts/doc_watch.py](scripts/doc_watch.py), [.github/workflows/doc-watch.yml](.github/workflows/doc-watch.yml).
- **Data / storage:** [data/watch/](data/watch/). Its results appear on `changes/`, in `feed.xml`, and in the footer and on provider and incident pages.
- **Tests:** [tests/test_doc_watch.py](tests/test_doc_watch.py) with the saved pages in [tests/fixtures/watch/](tests/fixtures/watch/) (see [tests/fixtures/watch/README.md](tests/fixtures/watch/README.md)).
- **Gotchas:** Raise `NORMALIZER_VERSION` when the cleaning rules change. A maintainer can try the watch against the live pages from a pull request by adding the label `watch-self-test`; that reads every page twice and writes nothing.

## Scripts

| Script | What it does |
|---|---|
| [scripts/build_site.py](scripts/build_site.py) | Builds the whole site into `_site/`. Local files only; no network. |
| [scripts/build_providers_md.py](scripts/build_providers_md.py) | Writes [data/providers.md](data/providers.md) from the YAML; `--check` reports a stale table. |
| [scripts/nc_data.py](scripts/nc_data.py) | Loads and cross-checks the data files, the config, the changelog and the watch records. |
| [scripts/nc_markdown.py](scripts/nc_markdown.py) | The Markdown renderer and link mapping used for every page. |
| [scripts/nc_wakeup.py](scripts/nc_wakeup.py) | The Wake-Up Call model and its exported inputs. |
| [scripts/nc_selfcheck.py](scripts/nc_selfcheck.py) | The $51 Self-Check: its questions, its verdict rules, its fixed sentences and the export its page reads. |
| [scripts/doc_watch.py](scripts/doc_watch.py) | The weekly doc watch. |
| [scripts/make_icons.mjs](scripts/make_icons.mjs) | `npm run icons`: draws the PNG and ICO files from [brand/](brand/). |

## Client scripts

| Script | Page | Storage | Network |
|---|---|---|---|
| [site/static/js/checklist.js](site/static/js/checklist.js) | `checklist/` | `localStorage` key `nightcapster.checklist.v1` | none |
| [site/static/js/providers.js](site/static/js/providers.js) | `providers/` | none | none |
| [site/static/js/wake-up-call.js](site/static/js/wake-up-call.js) | `wake-up-call/` | none | none |
| `assets/js/wake-up-call-data.js` (written by the build) | `wake-up-call/` | none | none |
| [site/static/js/self-check.js](site/static/js/self-check.js) | `51-self-check/` | none | none |
| `assets/js/self-check-data.js` (written by the build) | `51-self-check/` | none | none |

Each page works without its script. [tests/test_site.py](tests/test_site.py) checks that no script makes requests or sets cookies.

## Brand: logo, icons and social preview

- **Sources:** [brand/favicon.svg](brand/favicon.svg), [brand/favicon-16.svg](brand/favicon-16.svg), [brand/mark-cream.svg](brand/mark-cream.svg), [brand/mark-navy.svg](brand/mark-navy.svg), [brand/mark-on-navy-square.svg](brand/mark-on-navy-square.svg), [brand/social-preview.svg](brand/social-preview.svg).
- **Drawn by `npm run icons` into [site/static/](site/static/):** [favicon.svg](site/static/favicon.svg), [logo-mark.svg](site/static/logo-mark.svg), [favicon-16x16.png](site/static/favicon-16x16.png), [favicon-32x32.png](site/static/favicon-32x32.png), [favicon-48x48.png](site/static/favicon-48x48.png), [favicon.ico](site/static/favicon.ico), [apple-touch-icon.png](site/static/apple-touch-icon.png), [icon-192.png](site/static/icon-192.png), [icon-512.png](site/static/icon-512.png), [social-preview.png](site/static/social-preview.png). The build copies them to `assets/`.
- **Tests:** [tests/test_brand.py](tests/test_brand.py) (every page links its icons and social image, sizes, the brand sources match what the site ships).
- **Gotchas:** [brand/mark-navy.svg](brand/mark-navy.svg) is not used by the icon script (see Orphans). Edit [brand/](brand/), run `npm run icons`, and commit the results. Sleep, moon and cap theme; no drink imagery.

## Issue forms

| Form | File | How people reach it |
|---|---|---|
| Correction | [.github/ISSUE_TEMPLATE/correction.md](.github/ISSUE_TEMPLATE/correction.md) | The list on `corrections/`; the link in [CORRECTIONS.md](CORRECTIONS.md); [CONTRIBUTING.md](CONTRIBUTING.md); the link inside the "Did this help you?" form. |
| Incident | [.github/ISSUE_TEMPLATE/incident.md](.github/ISSUE_TEMPLATE/incident.md) | The list on `corrections/`; [CONTRIBUTING.md](CONTRIBUTING.md). |
| Did this help you or your business? | [.github/ISSUE_TEMPLATE/helped-me.yml](.github/ISSUE_TEMPLATE/helped-me.yml) | The footer of every page, the About section on the home page, and [README.md](README.md). Not in the `corrections/` list (see Method and Corrections). |

[.github/ISSUE_TEMPLATE/config.yml](.github/ISSUE_TEMPLATE/config.yml) leaves blank issues enabled. Forms are opened through `repo_url` from [site/config.yaml](site/config.yaml).

## Workflows

| Workflow | File | When it runs | What it does |
|---|---|---|---|
| CI | [.github/workflows/ci.yml](.github/workflows/ci.yml) | Every pull request; pushes to `main` | Installs the pinned packages, checks the provider table, builds the site, runs `python -m pytest`, then `npm ci`, HTML validation, browser install and `npm run browser`. A second job audits the Python and npm dependencies. |
| Doc watch | [.github/workflows/doc-watch.yml](.github/workflows/doc-watch.yml) | Mondays 06:17 UTC; by hand; on a pull request labelled `watch-self-test` | Runs the doc watch at most once a week, opens or updates issues and proposes new hashes in a pull request from the `doc-watch/hashes` branch. The labelled run is a self-test that writes nothing. |
| Deploy site | [.github/workflows/pages.yml](.github/workflows/pages.yml) | Pushes to `main`; after each completed Doc watch run on `main`; by hand; pull requests that change this file | Builds the site, passing in the date of the last successful doc watch run. It publishes only when Pages is switched on with this workflow as its source; otherwise it builds, notes that Pages is off, and stops without failing. Nothing is published from a pull request. |

## Tests

| File | What it checks |
|---|---|
| [tests/conftest.py](tests/conftest.py) | Shared fixtures: the site built once as of a fixed date, and a scratch copy of the repository. |
| [tests/test_data.py](tests/test_data.py) | Data agreement and the build's refusals (missing dates, sources, files, stale table, CNAME). |
| [tests/test_build.py](tests/test_build.py) | The site matches the data; changing data changes the site; templates hold no figures. |
| [tests/test_site.py](tests/test_site.py) | Links, page weight, no loads from other sites, CSP on every page, no cookies or requests, no email addresses, no analytics markers, readable without JavaScript, sitemap. |
| [tests/test_brand.py](tests/test_brand.py) | Icons and social preview. |
| [tests/test_wake_up_call.py](tests/test_wake_up_call.py) | The Wake-Up Call model and its export. |
| [tests/test_self_check.py](tests/test_self_check.py) | The $51 Self-Check rules, its export and its page: every rule-table row, every provider and answer, quoted text, dates, sources, wording and the form. |
| [tests/test_open_data.py](tests/test_open_data.py) | The JSON copies of the data files, llms.txt, the download notes and the open data check. |
| [tests/test_video.py](tests/test_video.py) | The home page demo video: its files, the player's attributes, captions, transcript, its place on the page and the `media-src` policy. |
| [tests/test_doc_watch.py](tests/test_doc_watch.py) | The doc watch, against [tests/fixtures/watch/](tests/fixtures/watch/). |
| [tests/test_feature_map.py](tests/test_feature_map.py) | Every path linked in this map exists; every site template, workflow and issue form, and every route the build writes, is mentioned here. |
| [tests/browser/check.mjs](tests/browser/check.mjs) | `npm run browser`: accessibility scan of every page in light and dark mode at desktop and phone width; works with JavaScript off; checklist ticks stay in this browser; Wake-Up Call figures match the build; the home page video waits for play and its captions load; the phone menu works by keyboard, tap and without JavaScript; no page talks to another site. |

## Repository-only documents and settings

These are not site routes of their own (some feed a page, as noted above).

- [CONTRIBUTING.md](CONTRIBUTING.md): how to help, what counts as evidence, and the checks to run. Linked as "Contribute" in every footer.
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- [LICENSE](LICENSE), [LICENSES/CC-BY-4.0.txt](LICENSES/CC-BY-4.0.txt) (data and documentation) and [LICENSES/MIT.txt](LICENSES/MIT.txt) (code). The footer links both licenses.
- [FEATURE_MAP.md](FEATURE_MAP.md): this file.
- [.github/pull_request_template.md](.github/pull_request_template.md): the pull-request checklist, including the box for this map.
- Pinned dependencies: [requirements.in](requirements.in) / [requirements.txt](requirements.txt) (build), [requirements-dev.in](requirements-dev.in) / [requirements-dev.txt](requirements-dev.txt) (tests), [requirements-audit.in](requirements-audit.in) / [requirements-audit.txt](requirements-audit.txt) (dependency audit), [package.json](package.json) / [package-lock.json](package-lock.json) (browser checks and icons).
- Tool settings: [pytest.ini](pytest.ini), [.htmlvalidate.json](.htmlvalidate.json), [.gitignore](.gitignore).

## Orphans

Files that exist but that no page or feature uses. Listed only; do not delete them on the strength of this list.

- [site/static/icon-192.png](site/static/icon-192.png) and [site/static/icon-512.png](site/static/icon-512.png) are generated and shipped, and their sizes are tested, but no page links them and there is no web app manifest.
- [brand/mark-navy.svg](brand/mark-navy.svg) is not read by [scripts/make_icons.mjs](scripts/make_icons.mjs) and is not shipped on the site.

## Keep it current

Any pull request that adds, moves or removes a feature, page, route, data file, script or workflow must update this map, tick the box in the pull-request template, and leave [tests/test_feature_map.py](tests/test_feature_map.py) passing.

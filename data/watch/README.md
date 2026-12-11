# Doc watch records

This folder is written by [scripts/doc_watch.py](../../scripts/doc_watch.py), which runs once a week
(see [.github/workflows/doc-watch.yml](../../.github/workflows/doc-watch.yml)). Do not edit it by hand.

The watch reads every source URL in [data/providers.yaml](../providers.yaml) and
[incidents/incidents.yaml](../../incidents/incidents.yaml), turns each page into plain readable text,
and compares a hash of that text with the hash stored here. It never changes the facts. When a page
has changed, it opens an issue so that a person can re-read the page and update the entry.

## What is stored

- `sources/<page>.json`, one file per source URL:
  - `url`: the page.
  - `hash`: SHA-256 of the page's readable text.
  - `lines`: a short hash of each line of that text. When the page changes, these show which lines
    are new. Only hashes are kept. The repository does not store copies of other people's pages.
  - `first_recorded`: the day the watch first recorded the page.
  - `last_changed`: the day the watch last found the page changed, or `null` if it never has.
  - `normalizer`: the version of the text-cleaning rules used. When the rules change, pages are
    recorded again without being reported as changed.
- `log.json`: the day of the last run that recorded anything, and a list of the changes found.
  The site's "What changed" page and Atom feed are built from this list.

A source URL with no file here is one the watch has not been able to read (for example a page that
needs JavaScript, or a site that refuses automated readers). Those pages are listed in an issue
in the job summary of each doc watch run (not in an issue) and are re-checked by hand.

## How a page becomes text

Scripts, styles, navigation, headers, footers, cookie and newsletter boxes and lists of related
articles are dropped. Dates and times are dropped from short lines such as "Last updated 3 March
2026", and kept inside sentences, because a changed date inside a sentence can be a changed fact.
Before the watch believes that a page changed, it reads the page a second time a few seconds later;
a page that differs between those two reads is treated as unreadable instead of raising an alarm
every week.

## What the watch does with what it finds

| Finding | Label on the issue | What a person does |
|---|---|---|
| A source page changed | `doc-changed` | Re-read the page, update the entry and `last_verified` if needed |
| A source link returns "not found" or "gone" | `broken-source` | Find where the page moved, or an archived copy |
| An entry was last verified more than 90 days ago | `reverify-due` | Re-verify the entry (see [METHODOLOGY.md](../../METHODOLOGY.md)) |
| A page cannot be read automatically | none; listed in the run's job summary | Re-check that page by hand at each re-verification |

Updated hash files reach `main` only through a pull request opened by the workflow.

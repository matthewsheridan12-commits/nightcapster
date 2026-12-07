# A published Cloud Run app and an A$25,672.86 overnight bill

- **ID:** 2026-04-google-cloud-18k-cloud-run
- **Provider:** Google (Google Cloud, AI Studio, Cloud Run)
- **Reported amount:** A$25,672.86 (about US$18,391.78)
- **Incident date:** April 2026 (day not given)
- **Reported:** 2026-04-22 (Tom's Hardware)
- **Evidence type:** Self-reported by the affected consultant (LinkedIn post), as relayed by the outlet
- **Last verified:** 2026-12-06

## What was reported

An Australia-based AI consultant said he woke to a Google Cloud bill of A$25,672.86 although his account had a A$10 budget. He said he had followed practices such as per-project API keys, separate billing accounts, two-factor authentication and audit logging. He reported that A$10,000 had already been charged when the budget alert arrived the next morning and A$15,000 more came through while he spoke to support. More than 60,000 requests were reported.

## Why it happened (as reported)

In his account, the attacker did not steal the key. They found a Cloud Run service he had published from AI Studio months earlier, called its public URL, and Google's proxy signed each request with the API key stored as a plaintext environment variable in the container. He also reported that nine Google Cloud safety features were off by default, and that Google automatically upgraded his account tier without notice when usage crossed $1,000, raising the cap to between $20,000 and $100,000.

## Outcome

Per the article, the charge appeared to have been waived and the transactions that went through were credited back by his bank. The issue was not settled; a meeting with Google managers was scheduled.

## What we confirmed in the source on 2026-12-06

- The A$25,672.86 / about US$18,391.78 figures, the A$10 budget, the 60,000+ request count, the publication date (22 April 2026) and the waived-charge statement appear in the article.
- Google's current docs confirm that Cloud Billing spend caps cover Cloud Run and Cloud Run functions as eligible services and that automatic tier increases exist for the Gemini API.

## What we could not confirm

- The exact incident date.
- The "nine safety features off by default" claim and the mechanism (proxy signing with the key) are the customer's account; we did not verify them against Google documentation.
- Whether the tier upgrade or a missing hard cap contributed is not established by the article beyond the customer's account.

## Provider-control lessons (these point to the facts in the dataset)

- Budgets (alerts) and spend caps (enforced) are different Google Cloud controls; the cap must be set on the service that is actually being billed. See Google in [providers.md](../data/providers.md).
- A published app can hold a key you forgot about; list what you have published.

## Sources

- [Tom's Hardware, 22 Apr 2026](https://www.tomshardware.com/tech-industry/artificial-intelligence/google-cloud-customer-wakes-up-to-usd18-000-bill-despite-usd7-budget-thanks-to-forgotten-public-api-key-attacker-put-in-60-000-requests-and-blasted-through-usd1-400-spending-cap)
- [Cloud Billing spend cap budgets (Google)](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)

*This page summarizes third-party reporting. It is not a finding of fault. To dispute anything here, see [CORRECTIONS.md](../CORRECTIONS.md).*

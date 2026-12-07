# A public Maps key and $10,138 of Gemini charges

- **ID:** 2026-03-gemini-10k-maps-key
- **Provider:** Google (Gemini API via Google Cloud)
- **Reported amount:** $10,138 charged to a credit card
- **Incident date:** March 2026 (day not given)
- **Reported:** 2026-05-13 (The Register)
- **Evidence type:** Self-reported by the affected founder, as relayed by the outlet
- **Last verified:** 2026-12-06

## What was reported

The CEO of a small company that uses Google Maps in its product said his normal bill never topped $50 a month. In March he received an email alert about a $3,000 charge, and while he searched for the cause another $5,000 was charged. By the time he shut down the API minutes later his card had been charged $10,138, almost entirely for Veo 3 video generation and Gemini image output tokens, services his product does not use.

## Why it happened (as reported)

He said his Google Maps key was exposed publicly because Google's guidance was to put it in the front end. A Truffle Security researcher quoted in the article explained that a Maps key can also access Gemini when the Gemini API is enabled in the same project. Google told The Register it recommends not using one key for multiple APIs and applying API and client restrictions, said it now mandates API restrictions when keys are created, and said it is no longer possible to create a key that can access both Gemini and Maps.

## Outcome

Google initially said it found no evidence of fraud and had not issued a refund. After the article, Google reimbursed him (The Register, 15 May 2026). The follow-up says Google would keep automatically expanding spending limits.

## What we confirmed in the source on 2026-12-06

- The $10,138 figure, the $3,000 and $5,000 sequence, the sub-$50 usual bill, and the Veo 3 / image-token description appear in the article.
- The reimbursement is stated in an update to the article and in the 15 May follow-up.

## What we could not confirm

- The exact day in March.
- Which spending caps he had in place; he said "all you get is alerts", which is his description.
- The cause is a researcher's explanation, not a finding by Google about this account.

## Provider-control lessons (these point to the facts in the dataset)

- A key meant for a map widget may also work for a paid AI API; check each key's allowed APIs and referrers. See Google key notes in [providers.md](../data/providers.md).
- Alerts arrived after charges had started; an alerts-only budget does not stop usage (Google's own wording).

## Sources

- [The Register, 13 May 2026](https://www.theregister.com/ai-ml/2026/05/13/google-users-fight-for-refunds-as-unauthorized-api-usage-bills-soar/5239160)
- [The Register, 15 May 2026](https://www.theregister.com/devops/2026/05/15/google-reimburses-register-sources-who-were-victims-of-api-fraud/5241429)

*This page summarizes third-party reporting. It is not a finding of fault. To dispute anything here, see [CORRECTIONS.md](../CORRECTIONS.md).*

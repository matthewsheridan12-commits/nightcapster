# A $250 cap that Google's system raised automatically

- **ID:** 2026-04-gemini-12k-tier-upgrade
- **Provider:** Google (Gemini API via Google Cloud)
- **Reported amount:** about AUD 17,000 (reported as about US$12,000)
- **Incident date:** 2026-04-29
- **Reported:** 2026-05-13 (The Register)
- **Evidence type:** Customer account plus a statement from Google, both reported by the outlet
- **Last verified:** 2026-12-06

## What was reported

An independent developer in Sydney, who had set a hard budget cap of $250 on a side project, said he woke on 29 April to card-decline emails and found charges of $500, $1,000 and $2,000 had gone through. He put the damage at about AUD 17,000 (about US$12,000). The Register's follow-up gives the figure as $17,000.

## Why it happened (as reported)

The developer said that after the incident his account showed a much higher tier ($100,000) than the $250 tier he expected. Google told The Register it believed the attacker had not changed the tier; the developer's usage, driven by the attacker, triggered Google's automated systems to raise the ceiling after meeting Tier 3 qualification (at least $1,000 USD in payments and 30 days since the first payment). Google's current Gemini API docs list tier caps of $250, $2,000 and $20,000-$100,000 and say accounts are upgraded automatically when criteria are met.

## Outcome

Google reimbursed him, per the 15 May follow-up. Google said it had not reconsidered its automatic tier-upgrade policy.

## What we confirmed in the source on 2026-12-06

- The $250 cap, 29 April date and the Google statement about automated tier raising appear in the 13 May article.
- The reimbursement and Google's refusal to reconsider the policy appear in the 15 May follow-up.
- Tier caps and upgrade criteria match Google's Gemini API billing page on 2026-12-06.

## What we could not confirm

- The dollar figure: the articles differ (US$12,000 vs $17,000). We record the lower USD number and flag it.
- How the key was exposed. He said he had never exposed his key; the follow-up refers to a hacker taking control of his account. We do not know which is right.
- That support could not see usage for up to 36 hours is the outlet's report of what Google told it.

## Provider-control lessons (these point to the facts in the dataset)

- A "cap" can be a tier ceiling that rises on its own. See the automatic-limit-increase row for Google in [providers.md](../data/providers.md).
- A project-level spend cap that you set yourself is a different control from the billing-account tier cap.

## Sources

- [The Register, 13 May 2026](https://www.theregister.com/ai-ml/2026/05/13/google-users-fight-for-refunds-as-unauthorized-api-usage-bills-soar/5239160)
- [The Register, 15 May 2026](https://www.theregister.com/devops/2026/05/15/google-reimburses-register-sources-who-were-victims-of-api-fraud/5241429)
- [Gemini API billing (Google)](https://ai.google.dev/gemini-api/docs/billing)

*This page summarizes third-party reporting. It is not a finding of fault. To dispute anything here, see [CORRECTIONS.md](../CORRECTIONS.md).*

# Stolen AWS keys and $14,000 of Claude calls on Bedrock in a day

- **ID:** 2026-07-bedrock-14k-day
- **Provider:** AWS (Amazon Bedrock, Claude models)
- **Reported amount:** $14,000 in a single day (usual bill $10 to $15 a month)
- **Incident date:** Not stated
- **Reported:** 2026-07-16 (InfoQ)
- **Evidence type:** Self-reported by an AWS consultant on LinkedIn, relayed by the outlet
- **Last verified:** 2026-12-06

## What was reported

A three-person agency with a normal AWS bill of $10 to $15 a month received a $14,000 charge in a single day after attackers extracted static access keys from an EC2 instance and ran Claude model invocations on Amazon Bedrock.

## Why it happened (as reported)

Per the consultant's account relayed by InfoQ, the team had experimented with a Bedrock chatbot using existing access keys. The keys carried Bedrock Full Access, and AWS had removed the model-access toggle in 2025, leaving all models enabled by default. The application was designed for Haiku with an expected bill under $100. InfoQ adds that Cost Explorer billing data lags up to 24 hours and AWS Budgets evaluates against it, so budget actions can fire after the money is spent (a point it attributes to practitioners).

## Outcome

Not stated in the article.

## What we confirmed in the source on 2026-12-06

- The $14,000 figure, the $10-$15 usual bill, the three-person size and the static-keys-from-EC2 cause appear in the article.
- The billing-data lag statement appears in the article.

## What we could not confirm

- The date of the incident and any refund or credit.
- The "model-access toggle removed in 2025" detail is the consultant's statement; we did not verify it against AWS documentation.

## Provider-control lessons (these point to the facts in the dataset)

- On AWS, blocking Bedrock with a budget works only from an Organizations management account; other accounts get alerts. See AWS Bedrock in [providers.md](../data/providers.md).
- Permissions matter as much as budgets: full Bedrock access on a static key was part of this story.

## Sources

- [InfoQ, 16 Jul 2026](https://www.infoq.com/news/2026/07/ai-agents-billing-guardrails/)
- [Blocking Bedrock usage with an AI budget (AWS)](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-block-bedrock.html)

*This page summarizes third-party reporting. It is not a finding of fault. To dispute anything here, see [CORRECTIONS.md](../CORRECTIONS.md).*

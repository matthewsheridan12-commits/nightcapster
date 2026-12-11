# An overnight Vertex AI job, a late alert and a C$75,951 bill

- **ID:** 2026-09-vertex-ai-76k-late-alert
- **Provider:** Google (Vertex AI on Google Cloud, Gemini 2.5 Flash)
- **Reported amount:** C$75,951 in charges (about US$53,530); cash bill C$72,496, of which C$63,896 was still claimed
- **Incident date:** 2026-09-28 to 2026-09-29
- **Reported:** 2026-12-02 (the account holder's post on r/googlecloud)
- **Evidence type:** As reported by the account holder. Self-reported in a public post; not independently confirmed
- **Last verified:** 2026-12-06

## What was reported

**As reported by the account holder.** This page is based on the account holder's own post on r/googlecloud (2 December 2026) and the Hacker News discussion of it (4 December 2026). We found no report by a news outlet that checked the billing records or support correspondence, and no public statement from Google. The figures below are the account holder's and have not been independently confirmed. All amounts are Canadian dollars, as the post states.

The account holder said an overnight Gemini 2.5 Flash job on Vertex AI ran from 28 into 29 September 2026, and that spending picked up around 10:00pm Eastern. Around 5:00am, they said, C$36,302 in startup credits ran out with no email, at the same time spend crossed a C$286 monthly budget. They said the first cost-anomaly email arrived at 7:42am, which they described as 9 hours and 42 minutes late, and that by then C$49,200 had been spent. They said they learned of the bill when their card declined an automatic C$8,600 charge at 11:34am, and that the decline stopped the job. They put the total charges at C$75,951.

## Why it happened (as reported)

In the account holder's account, the alerts they relied on did not arrive in time. They cited Google's cost-anomaly documentation, which says early-signal alerts are delivered with "an expected latency of 20 to 40 minutes from the time of usage." They said their C$286 budget had alerts at 50%, 80%, 100% and 120% of actual spend, plus 100% forecasted, and that the 50%, 80% and 100% emails never came. They said the 120% and forecasted emails arrived at 1:50pm, almost 9 hours after spend crossed the budget and 2 hours and 16 minutes after they had shut everything off. They also said the billing console showed C$0 owed at 11:40am and again after they paid the C$8,600 at 11:59am.

The post does not say what the job was doing or why its usage was so high. Google Billing, as quoted by the account holder, called it a "runaway Vertex AI job."

## Outcome

The account holder said that after they paid C$8,600, further card charges followed that afternoon for that morning's usage: C$4,200 at 12:44pm, C$35,600 at 4:19pm, C$43,600 at 5:40pm and C$47,000 at 9:31pm. They said the cash bill was C$72,496, and that after the C$8,600 payment C$63,896 was still claimed. They said Google Billing closed both of their cases as final and declined an adjustment, that the account was shut down in November, and that Google Collections asked for payment.

## What we confirmed in the source on 2026-12-11

- The timeline and amounts above appear in the account holder's r/googlecloud post, which we read through a public archive of the post on 2026-12-11. The Hacker News submission links to that post.
- Google's cost-anomaly documentation, read on 2026-12-11, says early anomaly alerts for Gemini API and Vertex AI workloads are a preview feature, use near real-time cost estimates, and are delivered "with an expected latency of 20 to 40 minutes from the time of usage."
- Google's spend-cap documentation, read on 2026-12-11, lists Gemini Enterprise Agent Platform (formerly Vertex AI) as eligible for spend cap budgets and says "the enforcement of spend caps isn't instant and any cost overages are billed as normal."

## What we could not confirm

- Any of the amounts, times or support replies. They are the account holder's account, and we did not see billing records, emails or support correspondence.
- Whether the 50%, 80% and 100% budget alerts were generated and not delivered, or never generated.
- Why the job used so much.
- Whether the later card charges were new usage or delayed charges for usage that had already happened.
- Whether a spend cap was available to this account in September 2026, or set.
- Google's position. We found no public statement from Google about this case.

## Provider-control lessons (these point to the facts in the dataset)

- Ordinary Cloud Billing budgets are "alerts-only": Google's own page says an alerts-only budget "doesn't automatically cap Google Cloud or Google Maps Platform usage or spending." An alert is a warning, not a stop. See Google in [providers.md](../data/providers.md).
- Cloud Billing spend-cap budgets now exist. A spend cap is scoped to one project and one eligible service, which includes Gemini Enterprise Agent Platform (formerly Vertex AI), and pauses new usage when estimated cost exceeds the amount. In-flight requests finish and accrue charges, and Google says enforcement "isn't instant." Spend caps are not available for invoiced billing accounts. See Google in [providers.md](../data/providers.md).
- Early anomaly alerts are a preview signal with an expected, not guaranteed, delivery time, and they do not stop spend.

## Sources

- [r/googlecloud, 2 Dec 2026 (the account holder's post)](https://www.reddit.com/r/googlecloud/comments/1yazk1p/google_sent_me_to_collections_20min_vertex_ai/)
- [Hacker News discussion, 4 Dec 2026](https://news.ycombinator.com/item?id=50760520)
- [View and manage cost anomalies (Google)](https://docs.cloud.google.com/billing/docs/how-to/manage-anomalies)
- [Cloud Billing spend cap budgets (Google)](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)

*This page summarizes the account holder's own report, which has not been independently confirmed. It is not a finding of fault. To dispute anything here, see [CORRECTIONS.md](../CORRECTIONS.md).*

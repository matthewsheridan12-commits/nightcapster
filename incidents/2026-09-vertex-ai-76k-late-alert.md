# An overnight Vertex AI job, a late alert and a C$75,951 bill

- **ID:** 2026-09-vertex-ai-76k-late-alert
- **Provider:** Google (Vertex AI on Google Cloud, Gemini 2.5 Flash)
- **Reported amount:** C$75,951 in charges (about US$53,000, per BlockTempo); cash bill C$72,496, of which C$63,896 was still claimed
- **Incident date:** 2026-09-28 to 2026-09-29
- **Reported:** 2026-12-05 (BlockTempo)
- **Evidence type:** As reported by the account holder, as covered by BlockTempo (2026-12-05)
- **Last verified:** 2026-12-06

## What was reported

**As reported by the account holder, and covered by BlockTempo (5 December 2026).** BlockTempo (動區動趨), a named news outlet, reported this case on 5 December 2026 under the headline "Vertex AI 警告遲到，Google 送出 176 萬天價帳單". The article retells the account holder's own post on Reddit and says Google had not publicly responded to the case when it was published. The figures below are the account holder's, as covered by BlockTempo. All amounts are Canadian dollars, as the article states.

BlockTempo reported that on the evening of 28 September 2026, Eastern time, the developer ran an overnight Gemini 2.5 Flash batch job on Vertex AI, and that costs began to climb quickly around 10:00pm. Around 5:00am on 29 September, it reported, C$36,302 in startup credits ran out, at the same time spending crossed a C$286 monthly budget. It reported that the first cost-anomaly alert arrived at 7:42am, 9 hours and 42 minutes later than the 20 to 40 minutes Google's documentation describes, and that about C$49,200 had been spent by then. It reported that the job stopped when the card issuer declined an automatic C$8,600 charge at 11:34am. It put the total for the night at C$75,951, about US$53,000 at the 5 December exchange rate.

## Why it happened (as reported)

In the account covered by BlockTempo, the alerts the developer relied on did not arrive in time. BlockTempo cited Google's cost-anomaly documentation, which says early anomaly alerts for the Gemini API and Vertex AI use near real-time cost estimates and are expected within 20 to 40 minutes of usage, and noted that the feature is still marked as a preview. It reported that the developer had set five budget alerts, at 50%, 80%, 100% and 120% of actual spend and at 100% of forecasted spend, and that the first three never arrived. It reported that the 120% and forecasted alerts arrived at 1:50pm, 2 hours and 16 minutes after the developer had shut the jobs off, and that the billing page showed C$0 owed at 11:40am.

The article does not say what the job was doing or why its usage was so high. It reported that billing support's reply called it a "runaway Vertex AI job" (失控的 Vertex AI 工作).

## Outcome

BlockTempo reported that after the developer paid C$8,600, the card was charged again between 12:44pm and 9:31pm, for C$4,200, C$35,600, C$43,600 and C$47,000. It reported that once the credits ran out, costs they had covered became a cash bill of C$72,496 including tax, and that after the C$8,600 payment Google still claimed C$63,896.

According to BlockTempo, the developer opened a support case on 29 September, and billing support wrote that evening that the account did not qualify for an adjustment. A formal adjustment request on 16 October was closed the same day as billing support's final decision. The article reported that Google declined to apply credits retroactively, that the account was suspended in November and its projects were closed one by one, and that a letter signed by Google's collections department said the account would be restored only once the full balance was paid. It also reported that Google announced on 30 October 2026 that spend caps were generally available, and said the caps for AI services trigger within minutes based on estimated cost.

## What we confirmed in the source on 2026-12-23

- BlockTempo's article, read on 2026-12-23, states the overnight Gemini 2.5 Flash batch job on Vertex AI on 28 to 29 September 2026, the C$75,951 total (about US$53,000 at the 5 December exchange rate), the first anomaly alert at 7:42am, 9 hours and 42 minutes late against the documented 20 to 40 minutes, the C$36,302 in startup credits, the C$8,600 payment, the C$72,496 cash bill and the C$63,896 still claimed, the refused adjustment, the suspension in November, the collections letter, and Google's 30 October 2026 spend-cap launch.
- Google's cost-anomaly documentation, read on 2026-12-23, says early anomaly alerts for AI workloads such as the Gemini API and Vertex AI use near real-time cost estimates, and that "the system delivers alerts with an expected latency of 20 to 40 minutes from the time of usage."
- Google's spend-cap documentation, read on 2026-12-23, lists Gemini Enterprise Agent Platform (formerly Vertex AI) among the services that can have a spend cap, and says "the enforcement of spend caps isn't instant and any cost overages are billed as normal."

## What we could not confirm

- The amounts, times and support replies themselves. They are the account holder's account, as covered by BlockTempo, and we did not see billing records, emails or support correspondence.
- Whether the 50%, 80% and 100% budget alerts were generated and not delivered, or never generated.
- Why the job used so much.
- Whether the later card charges were new usage or delayed charges for usage that had already happened.
- Whether a spend cap was available to this account in September 2026, or set.
- Google's position. BlockTempo reported that Google had not publicly responded to this case as of 2026-12-05.

## Provider-control lessons (these point to the facts in the dataset)

- Ordinary Cloud Billing budgets are "alerts-only": Google's own page says an alerts-only budget "doesn't automatically cap Google Cloud or Google Maps Platform usage or spending." An alert is a warning, not a stop. See Google in [providers.md](../data/providers.md).
- Cloud Billing spend-cap budgets now exist. A spend cap is scoped to one project and one eligible service, which includes Gemini Enterprise Agent Platform (formerly Vertex AI), and pauses new usage when estimated cost exceeds the amount. In-flight requests finish and accrue charges, and Google says enforcement "isn't instant." Spend caps are not available for invoiced billing accounts. See Google in [providers.md](../data/providers.md).
- Early anomaly alerts are a preview signal with an expected, not guaranteed, delivery time, and they do not stop spend.

## Sources

- [BlockTempo (動區動趨), 5 Dec 2026: Vertex AI 警告遲到，Google 送出 176 萬天價帳單](https://www.blocktempo.com/vertex-ai-gemini-alert-late-bill-google-collections-spend-caps/)
- [View and manage cost anomalies (Google)](https://docs.cloud.google.com/billing/docs/how-to/manage-anomalies)
- [Cloud Billing spend cap budgets (Google)](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps)

*This page summarizes the account holder's report, as covered by BlockTempo (5 December 2026). It is not a finding of fault. To dispute anything here, see [CORRECTIONS.md](../CORRECTIONS.md).*

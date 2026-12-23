# Incident files

One file per incident, plus the index in [incidents.yaml](incidents.yaml). Each file says what was reported, what we
confirmed in the source, and what we could not confirm. These are summaries of other people's reporting, not our own
investigation, and none of them is a finding of fault.

| ID | Provider | Reported amount | Reported |
|---|---|---|---|
| [2026-02-gemini-82k](2026-02-gemini-82k.md) | Google Gemini API | $82,314.44 in 48 hours | 2026-03-03 |
| [2026-03-gemini-10k-maps-key](2026-03-gemini-10k-maps-key.md) | Google Gemini API | $10,138 | 2026-05-13 |
| [2026-04-gemini-12k-tier-upgrade](2026-04-gemini-12k-tier-upgrade.md) | Google Gemini API | about US$12,000 | 2026-05-13 |
| [2026-04-google-cloud-18k-cloud-run](2026-04-google-cloud-18k-cloud-run.md) | Google Cloud / AI Studio | about US$18,391.78 | 2026-04-22 |
| [2026-07-bedrock-14k-day](2026-07-bedrock-14k-day.md) | AWS Bedrock | $14,000 in one day | 2026-07-16 |
| [2026-09-vertex-ai-76k-late-alert](2026-09-vertex-ai-76k-late-alert.md) | Google Vertex AI | C$75,951 (about US$53,000), as reported by the account holder and covered by BlockTempo | 2026-12-05 |

## Leads we have not verified (not included above)

These came up while researching. They are **not** part of the dataset until someone fetches the source and confirms the figures.

- A Register headline about an AWS user facing a roughly $30K Bedrock invoice ("Bedrock and a hard place: Claude adventure leaves AWS user staring down $30K invoice"). Seen only as a related-article link; the article itself was not read.
- InfoQ (16 Jul 2026) also describes a May 2026 case in which an autonomous agent given broad AWS access started very large compute jobs and the operator was charged $6,531.30 (later negotiated down to $1,894 according to InfoQ). It is a cloud-compute incident rather than an AI-API bill, so it is out of scope for v0.1.

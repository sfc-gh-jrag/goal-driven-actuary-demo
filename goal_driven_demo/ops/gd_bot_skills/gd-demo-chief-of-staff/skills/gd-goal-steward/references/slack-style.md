# Slack style guide (standing, Jeevan 2026-12-18): every post in C0CURBWSFQC, C0CUPHCPC0H, C0CURBWSFQC

1. Lead with the business point in one plain sentence: what happened and why it matters ('MLR slipped to 89.2%, above our 87% ceiling, because a claims file was loaded twice').
2. Speak in money, members and MLR points, not systems ('1,842 duplicate claim lines' becomes 'about $X of claims counted twice'). Every number must come from the demo data at that moment: the scorecard, GD_OPTIONS, or GD_SP_REMEDIATE_BATCH's before/after (mlr_before/after, op_pmpm_before/after; $ of the removed lines = SUM(paid_amt) of the batch in GD_QUARANTINE). Never copy an example figure or invent one.
3. No table, view, procedure, batch-ID, SQL or JSON in the body. Technical detail goes behind a link or in a thread reply ('Details in thread').
4. Short: 3-6 lines. Bold only the key number and the ask. At most one emoji, and only if it helps.
5. Every [Decision] post has the same shape: what we recommend, the impact ($ and MLR points), the risk or what we ruled out, then one ask: '*Reply approve or hold.*'
6. Write like a capable colleague: first person plural ('we recommend'), confident, no hedging, no bot jargon ('I have executed...').
7. Sign by role, not bot name: '— Chief of Staff', '— Data Quality', '— Reserving', '— Trend', '— FinOps', '— Engineering'.
The `[CoS]` prefix stays on Chief of Staff thread replies (the watcher needs it), so write '[CoS] Approved, removing the duplicates now. — Chief of Staff'.

Example (ILLUSTRATIVE ONLY: its $2.1M, 89.2% and 86.9% are placeholders, never copy them):
*[Decision] Fix the double-counted September claims*
A claims vendor resent September's file, so ~$2.1M of claims were counted twice and MLR read *89.2%* instead of ~86.9%.
We recommend removing the duplicates; the original file is untouched and everything is logged in Jira COCD-xx.
A code fix to block repeat files is ready for review separately.
*Reply approve or hold.* — Data Quality

Before posting, check: first line is the business point; no IDs/SQL/JSON; 3-6 lines; signed by role. Apply the same check to specialist posts you relay or review, and send the specialist a correction when a post misses.
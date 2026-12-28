# AI triage test: protocol, fixed before any complaint is read (2026-12-28)

**Question.** Given an alarm, does a language model reading the complaints rank real defects above false alarms better than numbers alone?

**Alarms.** EB05(own history) >= 2 with at least 5 complaints in 6 months. The threshold follows pharmacovigilance practice; it was not tuned. In the backtest it did **not** beat simple counting on precision, and that is reported.

**Outcome.** A recall for the same model family, a flagged model year and the same component group, reported within 12 months after the alarm, covering 1,000+ units.

**Sample.** 60 alarms with that outcome and 120 without, drawn at random from alarms dated 2015-01 to 2025-10, plus 20 hidden repeats to measure consistency. Up to 5 random complaints per alarm, all received before the alarm date. The ratio is artificial, so precision is re-weighted to the true rate.

**Blinding.** Make, model, year, dates, dealer names and campaign numbers are masked. Order is shuffled. The answer key is written to a separate file and not opened until the labels are saved and hashed. The model's own background knowledge of famous defects cannot be fully removed; this is a limitation.

**Labels (by Claude, no human review).** Per complaint: a failure-mode letter within the alarm (A = most common, then B, C...; X = unclear or not a defect) and severity 0-3 (0 nuisance or wear, 1 degraded, 2 loss of propulsion, braking, steering or fuel containment, or similar hazard, 3 crash, fire or injury described). Per alarm: a 0-100 judgement that a safety recall follows within 12 months.

**Comparisons.**
- Count: complaints in 6 months. EB05: statistical score.
- Structured model: logistic regression on counts, crash/fire/injury rates, vehicle age and component.
- Bag-of-words: TF-IDF logistic regression on all complaints behind the alarm.
- Both models train only on non-sample alarms whose 12-month outcome window closed before the alarm being scored.

**Primary metric.** ROC AUC of the AI judgement minus AUC of the best numeric baseline (count, EB05, structured), with a 95% bootstrap interval resampled by vehicle family. AI "wins" only if the interval excludes zero.
**Secondary.** AUC against bag-of-words; precision in the top 20% re-weighted to the true rate; formula score = share of mode A x mean severity; repeat consistency; severity 3 against NHTSA's crash/fire/injury fields.

## Amendment, made before opening the answer key (2026-12-28)
- Reading stopped after the first 100 of 200 shuffled cases, to limit usage. The order was random, so this is a smaller random sample, not a selected one. It widens the intervals.
- The repeat-consistency check is dropped. Repeats landed close together and were recognisable, so agreement would mean nothing. The first reading of each alarm is used.

## Holdout test, fixed before reading the holdout (2026-12-28)
The unread half of the frozen, shuffled sample (cases 101-200) is the holdout. Repeats and alarms already read are removed by code. Rubric and code are unchanged.
- **Primary:** AUC(AI) minus AUC(EB05), holdout only. EB05 is fixed as the comparator because it was the best numeric baseline in the pilot.
- **Confirmed** if that 95% interval excludes zero. **Supported** if the holdout AI interval is above 0.5, the lead is positive, and the pooled (pilot + holdout) interval excludes zero. Otherwise **not supported**, and only the smaller version is published.
- **Sensitivity:** drop holdout alarms that share a model family and component with a pilot alarm, because pilot outcomes had been seen by then.

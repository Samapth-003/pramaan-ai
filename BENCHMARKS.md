# Measured local benchmarks

## Protocol

The local diagnostic files are small, hand-authored fixtures. The verification cases were used for error analysis and regression fixes. They are development checks. They cannot establish general accuracy.

| Check | Result |
| --- | --- |
| Exact factual spans across eight texts | 7 of 9 gold spans, precision 1.000, recall 0.778, F1 0.875 |
| Seven-way verdict regression | 18 of 18, macro-F1 1.000 |
| Numeric subset including period and unit mismatches | 11 of 11 |
| REFUTED one-vs-rest F1 | 1.000 |
| Returned or excluded quote and URL checks | 17 of 17 |
| Decisive coverage | 11 of 18, correct on those 11 |
| Recall at 5 | 10 of 10 against 5 of 10 for keyword-only or vector-only |
| Profiled median assessment | 0.635 ms |

Retrieval uses ten versions of a revenue question against ten fiscal periods, with one relevant source per query. Removing the scope feature cuts recall to 5 of 10. Removing the other individual features did not change recall in this narrow test. Source metadata and vocabulary remain highly correlated. No broad ranking gain can be inferred. Candidates are evaluated separately from verdicts.

## Controlled inference

The generator makes 216 training pairs, 48 development pairs and 144 test pairs. Checkpoints are selected on development loss. Entity, object and period sets differ by split but use the same grammar. The held-out classification score was 144/144. The input already encodes aligned roles, which makes the task substantially easier than raw language inference. The 10-bin ECE and summed multiclass Brier score in the results file apply only to the model labels. A development-only temperature sweep is included for comparison. Tiny calibration errors on this templated task provide no guarantee of factual reliability. The engine returns null factual confidence.

A first run failed the plural form “sales were”. The grammar was corrected and that example remains a regression case. Two gold spans still fail extraction. The proposed 90% extraction F1 target remains unmet.

Reproduce with `python benchmarks/evaluate.py`. See [machine-readable results](benchmarks/results.json). Latency is a local measurement and will vary. Python allocation tracking recorded 79,998 peak bytes for the profiled sample. This excludes interpreter and native process memory. FEVER, SciFact, AVeriTeC and independent numerical datasets were unavailable for these runs. No external leaderboard score is reported.

# Progress · 12 December 2026

| Milestone | Verified work | Remaining work |
| --- | --- | --- |
| Baseline | Imported 0.2.0 and ran eight existing tests | Preserve interoperability |
| Local engine | A local, single-head alignment encoder handles the supported relation grammar. Comparisons between numbers use exact arithmetic. Implementations live in src/pramaan and scripts/train.py | Broader independent tasks |
| Validation | 21 tests passed with 94.53% executable lines reached. See tests/ and benchmarks/ for results, timings and resource measurements. | External evaluation and CI |
| Packaging | Independent wheel, VS Code launch files, Dockerfile, examples and scripts/interoperability.py | Windows, Docker and hosted builds |

Controlled English misses open-ended statements and implicit periods. Locations, entity linking, coreference, conditions and negation are limited. Fiscal labels are compared literally. No live search provider or pretrained unrestricted NLI model is bundled. Source independence is estimated. The model scores describe alignment, with no validated truth calibration. The two extraction misses concern a relative date and a flooding event.

[Evaluation report](BENCHMARKS.md) · [Next milestone](ROADMAP.md) · [Outstanding tasks](TASKS.md)

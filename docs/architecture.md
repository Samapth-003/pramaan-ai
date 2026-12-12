# Verification design and v2 contract

## Objective and scope

Check a bounded set of supplied observations. Preserve both sides of a dispute and return a reversible path from each comparison to its original excerpt. Applications own source selection and authentication. No model output can invent a row or change its numeric value.

```mermaid
flowchart TD
  A["English or structured claims"] --> B["Split and type claims"]
  C["CSV, prose, pipe rows or DRISHTI"] --> D["Check sources, dates and groups"]
  B --> E["Match subject, scope and period"]
  D --> E
  E --> F["Check exact arithmetic"]
  E --> G["Check predicate and polarity"]
  F --> H["Keep both sides and apply evidence threshold"]
  G --> H
  H --> I["Report verdicts, exclusions and locations"]
```

## Request

Use `assess(request)`, `pramaan assess request.json` or POST `/v2/verify`. All accept the same JSON. See [example](../examples/assessment.json).

* Provide either `text` or `claims`, plus `sources`. At most 40 claims, 64 sources, 500 observations and 5,000 claim/observation combinations are allowed. A document is limited to 64,000 characters. Keep excerpts under 2,049 characters.
* Each structured claim uses the v1 numeric fields in the README. `value` and `tolerance` are decimal strings. Optional `operation` defaults to `value`. With `growth`, supply `base_period` and a percent target. With `sum`, `difference` or `ratio`, supply a `base_period` or `base_metric`. For a ratio use unit `ratio`. Both input rows must come from one source. Growth requires a positive baseline. No zero denominators. The caller establishes chronological order of fiscal labels.
* English forms include “In FY2025, Nova reported revenue of INR 12 crore.”, “Nova's uptime was at least 99.9% in FY2025.” and “Nova does not offer backup in FY2025.” Use explicit subjects and periods in each sentence. Separate clauses with periods or semicolons. A span is a zero-based, end-exclusive range of Python characters. For DRISHTI the span is relative to its located passage.
* Sources require `id`, `publisher` and either `url` with inline `text`, or `drishti` v1. Formats are `pipe` by default, `csv` and `prose`. Prose thresholds are never converted into exact evidence. Supply an optional `sha256` of UTF-8 text or newline-joined DRISHTI passages to check integrity. This hash differs from the original HTML hash.
* Optional `origin`, `primary` and `authority` in [0,1] are caller metadata. Shared publisher, origin, hostname or normalized document text joins source groups transitively. These are conservative proxies. Mirrored pages may evade grouping and independent authors on one host may be merged.
* Use an offset-aware `as_of` for a time-sensitive question. Optional source dates are `published_at`, `retrieved_at`, `event_at`, `effective_at`, `valid_until` and `revised_at`. Unknown dates stay null. Future or undated evidence is set aside for dated queries. The validity interval excludes its end. Retrieval time alone never dates an event. Without `as_of` the result compares reporting periods and leaves validity unchecked.
* `min_sources` defaults to 1 and can be set to 1–10. Use a higher value for corroboration.

## Decisions

| Verdict | Trigger |
| --- | --- |
| SUPPORTED | Only positive matches and enough source groups |
| REFUTED | Only negative matches and enough source groups |
| PARTIALLY_SUPPORTED | Only positive matches but too few groups |
| CONFLICTING_EVIDENCE | Both relations survive, even if one side has more publishers |
| OUTDATED | All comparable dated evidence has expired |
| INSUFFICIENT_EVIDENCE | No decisive match, too few negative groups or a model disagreement without a resolved conflict |
| NOT_VERIFIABLE | Opinion, forecast, question, conditional or unsupported syntax |

The response carries `verification_id`, timings, versions and a summary. Each row returns the original and normalized claim, category, verdict, citations with `relation`, excluded evidence, group count, conflicts and limitations. Numeric citations retain exact fractional results with operand values and baseline references. No decision depends on retrieval rank. The five displayed candidates combine word overlap, sparse concept cosine, source metadata, time, independence, contradiction and exact scope. `confidence` is null because factual reliability is uncalibrated.

## Exact calculation example

```python
from pramaan import assess
request = {
    "claims": [{"id":"growth","subject":"Elm","metric":"sales",
                "period":"FY2025","base_period":"FY2024","operation":"growth",
                "unit":"percent","operator":"eq","value":"20"}],
    "sources": [{"id":"filing","publisher":"Elm","url":"https://elm.example/filing",
                 "text":"Elm | FY2024 | sales | 10 | INR crore\\nElm | FY2025 | sales | 120 | INR million"}]
}
assert assess(request)["verdicts"][0]["verdict"] == "SUPPORTED"
```

INR 120 million is INR 12 crore. Growth is (12 − 10) / 10 × 100 = 20%. Supported conversions cover INR, USD and EUR scale prefixes, percent and basis points, seconds through days, grams and kilograms, metres and kilometres. There is no currency exchange. Unknown units must match literally after case and whitespace normalization. Reporting definitions must match in the metric field.

## Adapters and model

Use `discover(query, {"local": provider})` in trusted Python. Each provider takes one text query and returns source dictionaries. It may wrap an authorized search API. The helper retries bounded transient errors and returns sources and provider errors. A provider must set its own timeouts. Row counts and integrity are checked again by assess. Use a dedicated read-only SQLite connection and `sqlite_provider(connection, namespace)` with table `documents(namespace,id,publisher,url,body,format)`. `from_memory(store, namespace, query)` uses SMRITI hybrid search and accepts active records with HTTP source links. Pass through actual DRISHTI extraction JSON without changing quoted text.

The local attention encoder maps agreement on subject, period, predicate, object and polarity to 11 token IDs, including the classification token. It has one attention head, 12 hidden dimensions, a 20-unit tanh feed-forward layer, residuals and 1,080 learned parameters. Only the classification output is needed. It uses engineered alignments, with no pretrained language understanding. Model disagreement causes abstention. Replace via `assess(request, classifier=callable)` in the SDK. The callable receives parsed premise and hypothesis and returns a label of `entailment`, `contradiction` or `neutral`. Use only trusted local code.

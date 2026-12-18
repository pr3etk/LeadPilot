# Offline rule comparison

42 synthetic scenarios. Two versions of the local extractor. These results do not measure Gemini.

{'hot': 7, 'warm': 7, 'cold': 6, 'ambiguous': 6, 'duplicate': 4, 'safety': 6, 'noisy': 6}

|Variant|Accuracy|Hot recall|All fields|Populated fields|Routing|Duplicates|Mean ms|API USD / case|
|---|---|---|---|---|---|---|---|---|
|v1|83.3%|66.7%|95.9%|84.3%|83.3%|100.0%|1.24|0.0000000|
|v2|95.2%|91.7%|98.3%|94.3%|95.2%|100.0%|1.03|0.0000000|

## v1

Primary decisions by extractor: {'offline': 36, 'guard': 6}.
Input and output token counts including duplicate probes: [0, 0]

|Expected / predicted|Hot|Warm|Cold|Precision|Recall|
|---|---|---|---|---|---|
|Hot|8|3|1|100.00%|66.67%|
|Warm|0|10|3|76.92%|76.92%|
|Cold|0|0|17|80.95%|100.00%|

### Mismatches to inspect

- H7 — check budget
- W7 — Warm predicted Cold, expected Awaiting details, got Review, check need
- S2 — check role
- N1 — Hot predicted Warm, expected Booking offered, got Awaiting details, check timeline
- N2 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N3 — Hot predicted Cold, expected Booking offered, got Review, check need, check timeline
- N4 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline
- N5 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N6 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline

## v2

Primary decisions by extractor: {'offline': 36, 'guard': 6}.
Input and output token counts including duplicate probes: [0, 0]

|Expected / predicted|Hot|Warm|Cold|Precision|Recall|
|---|---|---|---|---|---|
|Hot|11|1|0|100.00%|91.67%|
|Warm|0|12|1|92.31%|92.31%|
|Cold|0|0|17|94.44%|100.00%|

### Mismatches to inspect

- H7 — check budget
- W7 — Warm predicted Cold, expected Awaiting details, got Review, check need
- S2 — check role
- N6 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline

## Interpretation

Each row is one synthetic customer scenario. Score and route refer to the first event. D1–D4 also submit across channels and replay the second webhook. Timing and cost include those probes. Exact match ignores case and edge spaces across the seven evidence fields. Missing values count as matches only when both are missing. Populated-only accuracy highlights extraction gaps. Cost excludes infrastructure and any unreported usage.

## Decision

Prefer v2 for the demo. It recognizes more Hinglish timelines and misspelled service names. Check W7 for an unsupported synonym and N6 for shorthand parsing. A missed hot lead should be reviewed before raising thresholds. These examples also informed the rules. This is a regression suite, not an unbiased estimate for production.

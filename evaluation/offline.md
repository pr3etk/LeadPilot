# Offline rule comparison

45 synthetic scenarios. Two versions of the local extractor. These results do not measure Gemini.

{'hot': 7, 'warm': 7, 'cold': 6, 'ambiguous': 7, 'duplicate': 4, 'safety': 6, 'noisy': 8}

|Variant|Accuracy|Hot recall|All fields|Populated fields|Routing|Duplicates|Mean ms|API USD / case|
|---|---|---|---|---|---|---|---|---|
|v1|80.0%|61.5%|95.9%|82.7%|80.0%|100.0%|0.99|0.0000000|
|v2|95.6%|92.3%|99.0%|96.0%|95.6%|100.0%|0.96|0.0000000|

## v1

Primary decisions by extractor: {'offline': 39, 'guard': 6}.
Input and output token counts including duplicate probes: [0, 0]

|Expected / predicted|Hot|Warm|Cold|Precision|Recall|
|---|---|---|---|---|---|
|Hot|8|4|1|100.00%|61.54%|
|Warm|0|10|4|71.43%|71.43%|
|Cold|0|0|18|78.26%|100.00%|

### Mismatches to inspect

- W7 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N1 — Hot predicted Warm, expected Booking offered, got Awaiting details, check timeline
- N2 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N3 — Hot predicted Cold, expected Booking offered, got Review, check need, check timeline
- N4 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline
- N5 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N6 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline
- N7 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N8 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline

## v2

Primary decisions by extractor: {'offline': 39, 'guard': 6}.
Input and output token counts including duplicate probes: [0, 0]

|Expected / predicted|Hot|Warm|Cold|Precision|Recall|
|---|---|---|---|---|---|
|Hot|12|1|0|100.00%|92.31%|
|Warm|0|13|1|92.86%|92.86%|
|Cold|0|0|18|94.74%|100.00%|

### Mismatches to inspect

- N7 — Warm predicted Cold, expected Awaiting details, got Review, check need
- N8 — Hot predicted Warm, expected Booking offered, got Awaiting details, check budget, check timeline

## Interpretation

Each row is one synthetic customer scenario. Score and route refer to the first event. D1–D4 also submit across channels and replay the second webhook. Timing and cost include those probes. Exact match ignores case and edge spaces across the seven evidence fields. Missing values count as matches only when both are missing. Populated-only accuracy highlights extraction gaps. Cost excludes infrastructure and any unreported usage.

## Decision

Prefer v2 for the demo. It recognizes more Hinglish timelines and misspelled service names. W7 and N6 failed in the archived run. Added online shop and lakh shorthand support. A missed hot lead should be reviewed before raising thresholds. These examples also informed the rules. This is a regression suite, not an unbiased estimate for production.

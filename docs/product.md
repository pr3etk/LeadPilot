# Mini PRD • LeadPilot

## Problem and users

A small technology agency receives Instagram and website enquiries. A sales coordinator spends time copying contact details and chasing vague requests. A reviewer handles sensitive messages and unresolved cases. A buyer wants a useful response without repeated outreach.

## Phase 1 outcome

One record per identifiable buyer, an auditable decision for every event and a safe next action. An operator can simulate either channel, inspect a transcript and test a response without contacting anyone. The coordinator sees fit, reason, missing facts and current owner. A reviewer can accept or close a case. No external messaging is enabled.

## Acceptance criteria

1. Replaying an event leaves message and record counts unchanged. A shared email across channels resolves to one lead.
2. A supported request with missing details asks no more than two questions. A reply can upgrade the existing lead. No reply does not trigger a chase.
3. Clear prospects receive sample booking options. A valid selection records the offered slot once. Cold leads are parked.
4. Sensitive and low-confidence leads go to review. An opt-out prevents further automation. Failed model calls never authorize a send.
5. Offline and live evaluations report separate results. Two versions share the same fixtures. Failure cases remain visible.

## Measures and risks

Proposed release checks include Hot recall of at least 90% on a fresh labelled set, zero messages to flagged opt-outs and no duplicate action in the replay suite. Track median time from capture to first logged action, review acceptance rate and false merges in a future pilot. Synthetic latency excludes real delivery time. The demo cannot estimate conversion or revenue.

False merges can expose conversations, and an unrecognized manipulation could misroute a lead. Verify identity and instrument human corrections before real customer use. Cloud deployment, real appointment booking, team auth and outbound delivery are outside Phase 1.

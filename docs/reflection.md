# Reflection draft • review before submission

The most useful design decision was separating interpretation from action. The extractor supplies evidence. A small policy decides how to use it. That made a missed deadline phrase easy to diagnose and prevented the model from scheduling a meeting on its own.

The first regression run missed the shorthand “1.2L in 3 wks”. Extending the local parser recovered that case. On the expanded suite it still missed a budget in words and an indirect request for a storefront. Adding more expressions alone will not establish reliability on real messages. The next comparison should use the two live prompts and a fresh set labelled independently.

The offline pipeline has zero model API spend. Its measured processing times exclude model calls, network delivery and calendar access. A live run needs token pricing, latency and failure counts before any cost claim. Before production I would verify identities, implement a durable outbox, add signed webhooks and calibrate confidence with human decisions.

AI coding assistance was used for implementation, tests, evaluation fixtures, documentation and the captioned demo. This is a draft to personalize with the candidate’s own review and findings.

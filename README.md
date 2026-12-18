# LeadPilot • Phase 1

A local lead-qualification workflow for a small technology agency. Start with the demo, inspect the decisions and then run a provider-backed evaluation. All people and messages must be synthetic. No external messaging or calendar events are created.

## Run on Windows

Extract the ZIP first. With Python 3.12 and the Windows launcher installed, double-click Start-Windows.bat to create the environment, install packages and start the server. For manual setup, follow the steps below. In the folder containing app.py, open PowerShell. Use Python 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:8000/ in a browser. Keep this terminal open. Ctrl+C stops the server. On macOS/Linux run `python3.12 -m venv .venv`, `source .venv/bin/activate`, `python -m pip install -r requirements.txt` and `python app.py`. No Node build or cloud account is needed for offline mode. If using a Windows venv without activation, substitute `.\.venv\Scripts\python.exe` for `python` below.

## Static Vercel preview

The `preview/` folder is a standalone, read-only page with synthetic sample data. It does not include the Python API, interactive actions, or persistent storage. Deploy only that folder with the Vercel CLI by running `npx vercel --prod` from inside `preview/`; do not deploy the project root as a public app.

## Try it

Open **Simulate lead**. Select a channel and choose a preset. Process the lead. Use **Conversation** to enter a synthetic customer's reply, or **Activity** for transitions, signal weights, masked contact data and provider metadata. Try Hot then reply 1, Warm then reply “₹90k in 3 weeks”, Cold, and Adversarial. Accept and close the last case in **Review queue**. New examples use fresh contact aliases. To demonstrate a merge, reuse a synthetic email on both channels. A new submission is a new event even when the same contact is used.

The 12 seed records always use offline rules. Seed is enabled on an empty database unless SEED_DEMO=0. To reset a local demo, stop the process and move pilot.db and pilot.db.pending.db to a backup directory. Sessions persist across reloads. Refresh the inbox by clicking Inbox after an external request. This is a local single-user app without authentication. Never expose it on a public port.

## Enable live extraction

Copy .env.example to .env, enter your own GEMINI_API_KEY locally and restart. The default model is gemini-3.1-flash-lite. Set GEMINI_MODEL to another accessible model supporting structured output if necessary. Check account pricing and access first. See [structured output](https://ai.google.dev/gemini-api/docs/structured-output) and [model documentation](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite). Only message text is sent to Gemini, which may include contact details written in it. Use test data only. Inspect Activity for the actual extractor. “Gemini enabled” means a key was loaded. A fallback or guard entry is not a successful model response.

```bash
python -m unittest discover -s tests -v
python evaluate.py
python evaluate.py --live
```

The last command calls a paid or quota-limited service. It compares prompts v1/v2 on identical inputs in isolated SQLite stores. Each variant has 45 primary cases, four second-channel messages and four replays. Replays and local guards skip the provider. Retries can increase calls. Set both input and output USD-per-million rates before evaluation if cost estimates are needed. Without prices the report says unknown. Live results appear in evaluation/live.md and live.json and under Evaluation on refresh. Check engine counts and error types. Resolve any fallback before claiming a prompt comparison. Inspect the per-case table, explain remaining errors, justify the choice and record a fresh demo if demonstrating Gemini. The default app uses v2. Change the version passed in app.submit if the other prompt performs better.

## Persistence

SQLite is the tested path. Optional Supabase Postgres uses a private schema and the same SQL adapter. Install `python -m pip install "psycopg[binary]"` and set DATABASE_URL to your private direct or session connection URI with SSL, including the appropriate password encoding. The role must be allowed to create a schema. Use a dedicated test database, keep the leadpilot schema out of exposed API schemas and run a single worker. Test this path separately before claiming cloud integration. Evaluation always uses fresh local stores.

## Interfaces

Open /docs while online for FastAPI's interactive reference. The simulator and API share the same normalization function.

```json
{"mid":"ig-001","sender":{"name":"Riya","username":"riya.test","email":"riya@example.test"},"message":{"text":"I need an app"}}
```
POST /api/hooks/instagram

```json
{"submission_id":"web-001","form":{"name":"Riya","email":"riya@example.test","body":"Budget ₹90k in 2 weeks"}}
```
POST /api/hooks/website

POST /api/leads/{id}/reply accepts body and event_id. POST /api/leads/{id}/review/{accept|close|retry} handles review and failed delivery. POST /api/retry drains the pending write queue. GET /api/inbox supplies local CRM data and reports. Never send a new ID for a transport retry.

## Design and limits

- qualify.py validates two envelopes, checks untrusted messages and runs a named extractor. The offline extractor uses regex. It is not a language model.
- workflow.py coordinates identity matching, transactions, audit history and simulated delivery. store.py persists one JSON document per lead plus identity and event indexes. policy.py constrains transitions, decisions and response templates. No external agent framework is required.
- Maximum four outbound entries per lead lifetime. One clarification of up to two questions. No timed chase. Missing values earn zero. Low confidence below 0.60, ambiguity, conflicting identities or extraction failure require review. Opt-outs persist. Local checks are limited to known patterns. User text or an unexpected language can still fool an extractor. The model has no tools or authority to send.
- A failed write is retried up to three total attempts and saved in a separate local SQLite queue if possible. Complete disk failure, a failed startup connection, concurrent processes and real-world delivery guarantees are outside this demo. Real delivery would require a durable transactional outbox and provider idempotency keys.
- Offline tests and documentation are included. A full production rollout would require verified identities, auth, privacy controls, signed webhooks, calendar availability, monitoring and load testing.

## Submission map

Read docs/architecture.md, docs/rubric.md, docs/product.md, docs/reflection.md, prompts/README.md and evaluation/offline.md. The archived 42-case baseline is in evaluation/before. The final set has 45 scenarios. Use the separate PDF for learning and the captioned MP4 as an offline demo. Before submission run the live comparison, review the generated report and update the reflection in your own words. Push only reviewed source and synthetic results to a public repository. Ensure the video is accessible by link. No repository or form submission is performed by running this app.

## AI assistance and assets

ChatGPT/Codex drafted and tested the implementation, prompts, synthetic cases, documents and demo. Review all changes, independently validate the live run and disclose your own contributions accurately. Original interface with interaction inspiration from [CSS Buttons](https://cssbuttons.io/). Inter and Lucide licenses are in web/.

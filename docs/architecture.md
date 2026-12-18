# Workflow and storage

```mermaid
flowchart TD
 IG[Instagram sender + message] --> A[Normalize and validate]
 WEB[Website form] --> A
 A --> B{Event seen?}
 B -->|Yes| R[Return stored lead, no new action]
 B -->|No| G{Risk check}
 G -->|Clear| E[Gemini structured output or local baseline]
 E --> V{Schema and quote checks}
 V -->|Repair up to twice| E
 V -->|Exhausted| F[Provisional extraction and review flag]
 G -->|Flagged| U[Local guard, suppress outreach]
 U --> D
 F --> D
 V -->|Valid| D[Resolve aliases and prepare CRM change]
 D --> S[Score evidence in Python]
 S --> P{Routing policy}
 P -->|Opt-out| O[Suppress]
 P -->|Sensitive, ambiguous, failed| H[Review queue]
 H --> K[Assigned then closed]
 P -->|Hot| M[Offer demo slots and accept a reply]
 P -->|Warm| Q[Ask up to two questions]
 P -->|Cold| N[Park]
 M --> T[Log simulated delivery]
 Q --> T
 T -->|Retry exhausted| X[Failed delivery queue]
 T --> C[Commit record, identity, event and history]
 X --> C
 O --> C
 H --> C
 N --> C
 C -->|Write failure| W[Retry then local pending queue]
 W -->|Replay| B
 C -->|Next inbound message| A
```

Records are assembled in memory and committed together. No real outbound side effect occurs within a transaction. A lead document contains its UUID, current and prior sources, identity, qualification fields, status, owner, score, reason, confidence, signals, timestamps, messages and activity. A hashed alias points to one UUID. Event keys hash the channel and provider ID. Matching a shared email or normalized phone across sources permits a merge. A channel handle only links Instagram submissions. Conflicting matches trigger review without overwriting either alias. Unverified matches, shared phone numbers and missing identities need more work before deployment.

The activity feed masks detected email addresses, phone numbers and handles. It also replaces the exact sender name in the input. Arbitrary names, business details or locations may remain. The private CRM and retry queue contain raw synthetic data. Use synthetic data only.

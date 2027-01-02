# CampusDesk architecture and four-phase plan

## Shape
Claude Desktop --stdio--> gateway (MCP) --loopback HTTP + JWT--> services --> own SQLite file each.
`mcp dev` and tests use the same services in-process (`LocalClient`).

## Extension contracts (later phases add files, not edits)
- Service: package `services/<name>/` with `app.create_app(settings, tokens)`. Auto-discovered.
- Tools: module `gateway/tools/<name>.py` with `register(ctx)`. Auto-discovered.
- Output filter: module `gateway/middleware/<name>.py` with `create(ctx)` returning
  an object with `order` and `process(operation, data)`. It runs on every tool result.
  Resources and prompts that return user data must go through `ctx.call`.
- Events: services write an outbox row in the same transaction as the change and expose
  `events(after)` to faculty and the SERVICE role.
- Services never import each other. Dependencies are added to pyproject per phase.

## Features
| Phase | Service | Features |
|---|---|---|
| 1 | identity | Argon2id passwords, lockout, short-lived JWT, RBAC |
| 1 | academic | SGPA/CGPA, target and what-if, attendance buffer, grade events |
| 1 | scheduler | Exams, spaced repetition, .ics export |
| 2 | vault | AES-256-GCM, Argon2id key from passphrase |
| 2 | receipts | SHA-256, Ed25519 signature, timestamp, verify |
| 2 | audit | Merkle log fed by outboxes, inclusion proofs, signed roots |
| 2 | guard (filters) | Prompt-injection scan (PDF/code, hidden text), PII redaction |
| 3 | review | Local repo quality, missing docs, Bandit JSON |
| 3 | plagiarism | ast structure comparison and TF-IDF |
| 3 | early warning | Attendance/marks CSV (pandas), draft emails (never sent) |
| 4 | rag | LangChain, pypdf, sentence-transformers, Chroma, cited answers |
| 4 | jobs | Remotive/Arbeitnow, ATS score, cover-letter drafting |
| 4 | system tests | pytest and MCP Inspector verification of every tool |

## Limits of the original spec, decided now
1. readOnlyHint/destructiveHint are hints. A client may or may not prompt. The role
   checks inside services are the real enforcement.
2. All roles, keys and databases live on one machine. Its owner can bypass them, and the
   first faculty account can be claimed by whoever registers it first. Real multi-user
   trust needs a server the students do not control.
3. Receipts prove what the key holder signed using that machine's clock.
4. A Merkle root stored beside the data can be recomputed by an attacker. Phase 2 exports
   signed roots to be kept elsewhere. Events are only protected once ingested.
5. PII cannot be restored inside Claude's chat reply by a local server; originals are
   restored only in files that tools write. Text typed or attached in chat is not masked.
6. Injection scanning reduces risk; it cannot guarantee detection.
7. GitHub Jobs was shut down in 2021, so it is not a job source.
8. "Offline" RAG needs one model download first, and retrieved passages still go to Claude.
9. Claude writes emails and cover letters from tool data; the server calls no paid LLM API.

## Assumptions to confirm
10-point scale (O=10 ... P=4, F=0); 75% default attendance; re-recording a course
overwrites it; events use local ("floating") time.

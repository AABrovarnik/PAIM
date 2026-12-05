# Карта компонентов и ответственность

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

| Компонент | Владелец ответственности | Вход → выход | Reuse / границы |
|---|---|---|---|
| Coordinator | PAIM orchestration | intent/context → workflow result | OpenClaw candidate; no DB direct |
| AITM PS01 | Functional module | message → triage/alert candidate | неизменный prompt/schema |
| AITM PS02 | Functional module | message → actions | неизменный prompt; backend checks Core |
| AITM PS03 | Core execution + AITM specification | validated candidates → machine/presentation | reuse renderer; no LLM |
| Identity/Priority | Core | refs/evidence/weights → IDs/score | A01/A04, no independent duplicates |
| Policy/Approval | Core | scoped request → allow/deny/approval | A07 exact payload, one-use future |
| Scheduler | Core | approved schedule → job/outbox | A06; SQLite prototype, one authority |
| Integration Gateway | Core boundary | typed read/effect → provider result | MCP first after capability proof |
| Evidence Registry | shared service | source/version/span/claim → proof refs | no guarantee entailment from citation |
| Memory | shared service | confirmed preferences → scoped context | structured private store |
| Knowledge | shared service | approved versions → retrieval | original stays authoritative |
| Audit | Core | correlation/decision → redacted event | immutable operational trace, purge policy |
| Codex/ChatGPT | development plane | spec → artifacts/test evidence | no prod access by default |
Other modules Finance/Project Analysis are potential consumers only. Keep AITM inside PAIM; shared KM logical package, separate repository only after independent consumers/contracts and owner decision. 

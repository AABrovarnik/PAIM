# Реестр архитектурных решений (ADR)

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

All proposed unless specified. Owner decision/date/evidence appended after independent QA; no self-approval.
| ADR | Proposal / alternative | Consequence / gate |
|---|---|---|
| 01 | PAIM platform with modules vs standalone assistants | shared state, approve boundaries |
| 02 | one logical coordinator vs independent competing agents | single routing authority |
| 03 | AITM module vs separate app | preserve prompts and scoped contract |
| 04 | shared Core vs copied algorithms | reuse A01/A04/A06/A07, contract tests |
| 05 | external SoT + PAIM-owned internal state vs full mirrored CRUD | owner chooses organizer and field authority |
| 06 | typed gateway, MCP preferred vs direct tools | capability T00; fallback same scope |
| 07 | short context / structured memory / operational state separate | retention and ACL required |
| 08 | Evidence Registry vs unstructured citations | entailment checks by risk |
| 09 | shared KB logical package vs separate repo immediately | start versioned corpus; separate repo after consumers |
| 10 | Skills-first vs multi-agent by default | measure quality/cost/latency before expansion |
| 11 | OpenClaw candidate vs own coordinator/ready platform | T00 no-go if unsafe |
| 12 | PostgreSQL candidate vs SQLite production | isolation/restore/ops budget gate |
| 13 | SQLite local test only vs parallel production store | no duplicate authority |
| 14 | independent QA prior to implementation | review is not authorization |
| 15 | preserve AITM v1.0 + baseline (fixed by prior approval) | no runtime changes in pack |
Open decisions: organizer, deployment topology, privacy classes/cloud model policy, retention/backup, notification channel/quiet policy, budget/caps, KB corpus, phase order. Owner approves each or records accepted limitation before implementation. No new paid models or platform purchase.

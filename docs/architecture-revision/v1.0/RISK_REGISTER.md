# Реестр рисков

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

Severity provisional H/M/C; status OPEN unless historical scope fixed. No new test results.
| Risk | Related | Severity | Mitigation / closure evidence |
|---|---|---|---|
| R01 split-brain tasks/events | AR01 | C | approved SoT matrix; conflicting update test |
| R02 duplicate scheduler/approval | AR02 | H | one authority, restart/replay contract |
| R03 unknown check accepted | AR03 | H | missing/stale/unknown backend -> review tests |
| R04 citation not entailment | AR04 | H | labeled negation/conditional/date/commitment cases; P0 review |
| R05 generic notification | AR05 | H | approved title/time/ref; revoked redaction |
| R06 stale schedule after update | AR06 | H | completion/cancel/snooze/recur/version race tests |
| R07 cross-project/owner memory leak | AR07 | C | pre-retrieval and use ACL, purge/restore tests |
| R08 untested live effects | AR08 | C | T00 read-only then separate write gate |
| R09 worker permission escalation | AR09 | C | scoped handoff, deny tools, bounded budget/depth |
| R10 branch/doc drift | AR10 | M | pinned ADR and source register |
| R11 unknown provider delivery | AR06/08 | H | durable operation id, fencing/reconcile, no blind retry |
| R12 degraded coverage hidden | AR08 | H | outage and incomplete page -> partial, manual review |
| R13 paid cost / resource exhaustion | AR09 | H | quota/cost preflight, cap, no paid fallback |
| R14 deleted knowledge reappears | AR07 | H | tombstone and backup purge replay |
| R15 unsafe title / external freshness | AR05/06 | H | separate trusted display and true observation |
No risk silently accepted. QA marks confirmed/suspected/design gap/not applicable with evidence and severity; owner decides residual risks. 

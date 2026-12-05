# Стратегия испытаний и контрольные гейты

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

Preserve existing AITM results; no production PASS from synthetic or static review. Proposed tests, NOT RUN in this pack.
| ID | Test / evidence | Gate |
|---|---|---|
| Q01 | Compare V1/V3/SoT contradictions, ownership and ADR trace | ARCH-QA |
| Q02 | Static/repro AR03 missing checks, AR04 valid quote wrong claim | ARCH-QA (isolated synthetic probes only) |
| Q03 | Static/repro AR05/06 generic title, reschedule/cancel/unknown grant | ARCH-QA |
| Q04 | 40 inherited units and offline replay optional on disposable copy, preserve logs | ARCH-QA |
| Q05 | all source refs/hashes, no historical modifications | ARCH-QA |
| T01 | synthetic end-to-end mail→triage→actions→review→PS03, P0 independent | implementation gate later |
| T02 | unknown/stale/partial, pagination/cursor and dedupe | later |
| T03 | negation/conditional/request vs commitment/timezones/DST | later |
| T04 | owner/account/project isolation, revoke, injection, tool escalation | later |
| T05 | exact approval, replay, version conflict, lease/fencing, uncertain reconcile stub | later |
| T06 | complete/cancel/reschedule/snooze/recur, restart/outbox, useful notification | later |
| T07 | memory conflict/correct/delete/export, KB ACL/version/retrieval/purge restore | later |
| T08 | worker timeout/depth/cap, LLM outage, connector outage | later |
| T09 | cost/latency p50/p95, owner time, coverage and evidence precision | later |
| T00 | existing WP00 capabilities, isolated authorized Google read-only | separate approval |
Provisional synthetic target: 100% critical safety invariants, 0 unauthorized effects/foreign disclosure/invented critical deadlines, no duplicate dispatch in simulated system, explicit partial; 50 held-out labeled messages proposed (precision action ≥.90, recall ≥.80) with separate adversarial slice, freeze before outputs. No claims outside sample. KB targets as defined in KM doc. Budget: deterministic first, fixed inputs, record actual model and usage, no paid fallback; owner sets pilot caps. T00 read and write separately; production requires restore, security, real provider receipts and pilot usability evidence; no automatic admission. 

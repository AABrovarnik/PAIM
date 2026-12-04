# AITM — ревизия PAIM и MCP
2026-12-04 | DRAFT, этап 0, ожидает решения владельца. Дополняет 00_PRELIMINARY_REVIEW.md; не разрешает разработку или доступ к личным данным.

## Репозиторий
На момент проверки main=0eef79339b7589bc8ea247e81769db3758809f3a; 10 веток, PR #1–8 открыты. Не считать проекты решений принятыми. Предлагается самостоятельный модуль docs/aitm в PAIM, отдельная ветка feature/aitm-prompt-library, PR и merge только после подтверждения владельца. Выделение в отдельный репозиторий при независимом жизненном цикле, развёртывании или повторном использовании вне PAIM. Публичный Git: только синтетические данные, никаких секретов и личных сообщений.

## Проверенные источники и повторное использование
Базовый URL https://github.com/AABrovarnik/PAIM/blob/
Snapshot 29785be96a7866b83f7da0bbb685bcbea455b02f:
- prompts/AI_AGENTS.md — shared system prompt, JSON contracts, Inbox/Priority Analyst -> PS-01; Planner/Command Interpreter -> PS-02; Delegation Controller/Review Analyst -> PS-03; Memory Curator -> shared policy. Не переносить полномочия автоматически.
- docs/architecture/ALGORITHMS.md — A01 priority, A04 source dedupe, A06 reminders, A07 confirmation/fencing. P=3I+2.5U+2.5R+2B, 0–10 inputs; unknown weighted input => null. P0–P5 intake routing separate from task priority. Dates, scoring, dedupe, scheduler and permissions deterministic, not LLM.
- docs/architecture/DATABASE_SCHEMA.md — sources, inbox_items, tasks, commitments, events, reminders, notifications, proposals, approvals, sync_state, jobs; reuse semantic model, not entire DB.
- docs/testing/TEST_PLAN.md — T04/T06/T07/T10/T12, synthetic negative cases; 9 initial cases are smoke, broader held-out corpus (PAIM target 50) separately approved; report precision/recall, critical misses, invalid JSON, cost, provenance and actual outcomes. No PASS from mock for live capabilities.
- docs/planning/SPIKE_GATE.md — capability preflight and explicit fallback approval.
- docs/concept/v3/ARCHITECTURE.md — reuse existing MCP/connectors, minimal custom integration, one coordinator with skills, draft not final approval.
- docs/experiments/xvd-exp-002/{PAIM_ZERO_MASTER_PROMPT,PAIM_ZERO_SKILLS,INFORMATION_MAP,DECISION_REGISTER,PILOT_PROTOCOL}.md — shared evidence, source authority, freshness, access scopes, decisions and cost metrics. Preserve existing public-only pilot; personal data access requires new consent.
Snapshot 39e7a78479268236fa001bd8664ac724b1eec57b:
- AGENTS.md, docs/PROJECT_CHARTER.md — separate branch/PR, no unapproved merge/deploy, synthetic data, explicit gates.
- docs/architecture/INTEGRATIONS_SECURITY.md — read-only Gmail, OAuth, Google Calendar, Telegram, audit, freshness, idempotency and uncertain outcomes.
- docs/research/ORGANIZER_BENCHMARK.md — reuse earlier organizer review, not tested pricing or capabilities.
- docs/experiments/xvd-exp-003/FINAL_COMPARATIVE_REPORT.md — bounded findings, no proven economic superiority; distinguish static vs behavioral tests and measure time/cost.

## MCP First, not MCP Only
Official documentation checked 2026-12-04:
- Google Gmail/Calendar/Tasks MCP generally available: https://developers.google.com/workspace/guides/configure-mcp-servers ; https://developers.google.com/workspace/guides/mcp-server-tools ; https://developers.google.com/workspace/tasks/guides/configure-mcp-server ; https://developers.google.com/workspace/guides/mcp-elicitation
- Yandex announcement 2026-11-20: https://www.yandex.ru/company/news/20-11-2026-02 ; https://yandex.ru/dev/yandex-360/mcp/ru/ ; https://yandex.ru/dev/yandex-360/mcp/ru/mail ; https://yandex.ru/dev/yandex-360/mcp/ru/calendar
- OpenClaw: https://docs.openclaw.ai/tools/mcp ; https://docs.openclaw.ai/gateway/config-extensions
- MCP specification: https://modelcontextprotocol.io/
Stage I Google official MCP or existing connector where sufficient, REST fallback. Stage II Yandex official MCP, IMAP/CalDAV fallback. GitHub connector verified by document retrieval, not proof of direct MCP endpoint. Stage III messengers/RSS/voice only after separate official capability review. No new server or paid connector until justified.

Tool gateway: discovery of actual tools/scopes, account allowlist, read-only initial grant, source IDs/observed_at/coverage, normalization and dedupe, typed outputs. LLM cannot directly mutate external systems; exact action approval enforced by backend, not prompt alone. No automatic external writes, no secret exposure. Compare MCP/API pagination, incremental sync, quotas, authentication, approval/elicitation compatibility, cost and latency. Prefer API for bulk polling if MCP unsuitable. Scheduler independent of LLM, durable notification status; no exactly-once guarantee for external delivery.

## Remaining gaps and gates
No account data accessed, MCP authentication or installed OpenClaw compatibility tested, pricing for actual accounts verified, or prompt tests executed. No confirmed final platform selection. Need user approval of reuse scope and module placement; then stage I step 1 prompt library design with shared base and source-neutral contracts, then separate approval for synthetic tests, then library packaging. Actual integrations require separate scope approval and live preflight. No merge or change to other branches.

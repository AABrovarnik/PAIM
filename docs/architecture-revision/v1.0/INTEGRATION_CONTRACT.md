# Интеграционный контракт

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

MCP First is preference, not verified availability. Use ready adapter if it meets same typed contract; REST fallback only equivalent scope, no silent permission widening. No actual external access in this revision.
ReadRequest: owner_id, account_ref, provider, collection, operation allowlist, filter/window, cursor, limit, purpose, correlation_id. ReadResult: status ok/partial/unavailable/denied/stale, objects[{external_id, object_type, version, observed_at, effective_at, source_ref, sanitized fields}], next_cursor, coverage, error_code, retry_after if known. Scope checks before fetch and response; pagination incomplete -> partial. Cursor checkpoint after transactional persist; tombstones/deletions, periodic reconcile; explicit manual import mode. TTL per object class, no future observation fresh. 
Future WriteIntent: operation_id, owner/account/destination, operation, payload_hash, target_version, expiry, approval_id, idempotency_key. WriteResult: applied/conflict/rejected/failed/uncertain, provider_ref/version/receipt if observed. Recheck exact payload, current scope, version, one-use approval, lease token; uncertain -> reconciliation only. No provider write adapter now.
| Provider | Pilot read | Future gate |
|---|---|---|
| Gmail | approved synthetic test mailbox/label only | no send/labels/mark-read by default |
| Tasks | selected test list, date-only | confirm organizer and write separately |
| Calendar | selected test calendar, timezones/all-day/freebusy | exact approval, provider capability |
| Telegram | dedicated approved test bot/private owner | no real send now; receipt semantics |
| GitHub | project refs, commits, docs | no auto merge |
| Яндекс / MAX / WhatsApp | out of current scope | stage II or later approval |
OAuth min scopes, vault references, redacted logs, rate limits/circuit breaker, no secrets in public Git. No claim actual provider API/price support; T00 official docs and authorized local smoke required after owner approval. 

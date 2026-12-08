# PAIM-P02-ARCH-QA — независимая архитектурная экспертиза

## 1. Паспорт
| Поле | Значение |
|---|---|
| ID / версия | P02-ARCH-QA / 1.1 |
| Статус | PREPARED / WAITING A2 / NOT STARTED |
| Исполнитель | Независимый Codex, свежий контекст, не автор решений |
| Среда | PAIM-ARCH, feature/paim-p01 |
| Бюджет | $0, существующая подписка |

## 2. Цель
Проверить SoT, архитектуру единого реестра, безопасность, отсутствие дублирования и целесообразность кандидата после A/A2. Это статическая архитектурная экспертиза, не runtime XVD P02-D и не приёмка владельца.

## 3. Исходные данные
- [Решения](OWNER_DECISION.md), [план](PILOT_PLAN.md), [требования](../../architecture-revision/v1.0/TASK_MANAGER_REQUIREMENTS.md), [TM-R01](../../research/TM_R01_RESEARCH.md), регламент, AGENTS.
- P01 owner decision, R1 REPORT/XVD, исторический ARCH-QA, AITM v1.0/runtime v0.1.2, A01/A04/A06/A07, XVD; установить точные paths/ref.
- P02-A pinned 2c4e579f48c2030af5abda56eca566cd89c73a57: [REPORT](A/REPORT.md), [matrix](A/CAPABILITY_MATRIX.md), [read-only](A/evidence/READ_ONLY.md), [tests](A/evidence/TESTS_AND_USAGE.md). A принят с ограничениями: Projects BLOCKED, remote CRUD NOT RUN, 8 PR/0 Issues, fixture не remote proof.
- [A2 ТЗ](P02_A2_TASK.md), [access procedure](PROJECT_ACCESS_PROCEDURE.md); на момент запуска получить A2 report/commit/evidence и owner review. Если A2 не завершено, не запускать QA без отдельного решения владельца. При partial A2 явно отметить недоказанное; не подменять локальным fixture. Private evidence читать только с разрешением, не публиковать его в PAIM.
- [B ТЗ](P02_B_TASK.md). Freeze актуальный SHA запуска и источники, не полагаться на moving links.

## 4. Требования и план экспертизы
| ID | Предмет | Проверка |
|---|---|---|
| Q01 | Требования | Trace multi-channel, registry, CRUD, queue, tracking, chronology, KB, public/private; approved vs proposal/future |
| Q02 | SoT | Object/field ownership tracker/PAIM/Google/Git/KB; logical ID, version, conflicts, delete/revoke, no duplicate master/sync loop |
| Q03 | Разделение функций | LLM/deterministic/tracker/KB/owner; reuse A01/A04/A06/A07/PS03; single scheduler, eligibility/order/deps/cycle, date/time, reconcile, no duplicate CRUD |
| Q04 | Security | Scope/injection/stale/partial/revoke/uncertain/P0; independent private repo/Project ACL, broad OAuth scopes, cleanup, secret isolation, public copies, sanitized outward changes, migration/rollback |
| Q05 | Целесообразность | A/A2 actual capabilities vs docs/fixtures; native history gaps, order vs sort, export/restore, observer/permissions; alternatives Plane/OpenProject/Tasks; cost and arithmetic TM-R01; no claims beyond proof |
| Q06 | Дизайн B | Fair A/B, holdout freeze/blindness, strict/semantic scoring, P0/visible/ready, evidence and resource cap, XVD independence |
| Q07 | Гейты | A accepted limitations; A2 actual evidence/remaining gaps, separate B approval, no automatic C/D/live, measured workload benefit, minimum architecture |

## 5. Метод
1. Безопасно синхронизировать existing PAIM-ARCH, verify git status/remote/SHA/scope, read current instructions and sources.
2. Один независимый экспертный контекст; статически сверить документы, relevant code и A/A2 evidence. У каждого finding file:line/commit; distinguish inspected/reproduced/NOT RUN, severity, impact, minimal remedy, owner decision.
3. Проверить непротиворечивость доступа, фактическую историю, ограничения A2 и отсутствие выхода за sandbox; не запускать повторно remote smoke и не исправлять архитектуру в этой сессии.
4. Проверить критерии B и минимальную последовательность дальнейших работ. Рекомендовать только обоснованный следующий шаг.

## 6. Ограничения
Отдельный запуск после A2 owner review. Existing subscription, один координатор, GPT-6.2 Sol Medium candidate, фактические model/effort/tier/quota фиксировать, UNKNOWN если недоступно. Без install/paid API/new rights/credentials/real data/remote mutations (кроме разрешённой публикации отчёта)/VPS/merge/deploy/Stage II. Не изменять исторические материалы, чужие файлы и visibility, не reset/force push. Не публиковать private raw logs/IDs/URLs/secrets. Read-only official docs допустимы. Не переисполнять эксперимент автоматически.

## 7. Проверки и критерии приёмки
Q01–Q07 покрыты trace matrix; по каждой проверке указаны evidence и limits. Findings severity/impact/remedy, contradictions/missing evidence, native vs adapter vs gap. Ноль неразрешённых эффектов, $0 дополнительных расходов. Экспертный READY/READY WITH CONDITIONS/NOT READY только для следующего согласованного шага, не production. Итоговая оценка владельца. 

## 8. Отчётные материалы
`QA/ARCH_QA_REPORT.md`, `QA/TRACE_MATRIX.md`, `QA/FINDINGS.md`, `QA/USAGE.md`. Команды/exit codes/источники/ограничения/ресурсы. Commit/push только отчётных материалов в согласованной ветке, verify remote SHA/readback; без Drive.

## 9. Контрольные точки
A2 завершено и рассмотрено → отдельная команда запуска QA → independent review → публикация → stop → owner decision B. Не запускать B/C/D автоматически.

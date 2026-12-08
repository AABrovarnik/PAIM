# PAIM-P02-ARCH-QA — независимая архитектурная экспертиза

## 1. Паспорт
| Поле | Значение |
|---|---|
| ID / версия | P02-ARCH-QA / 1.2 |
| Статус | AUTHORIZED / NOT STARTED (запуск владельцем по ссылке) |
| Исполнитель | Независимый Codex, свежий контекст, не автор решений |
| Среда | PAIM-ARCH, feature/paim-p01 |
| Бюджет | $0, существующая подписка |

## 2. Цель
Проверить SoT, архитектуру единого реестра, безопасность, отсутствие дублирования и целесообразность кандидата после A/A2. Это статическая архитектурная экспертиза, не runtime XVD P02-D и не приёмка владельца.

## 3. Исходные данные
- [Решения](OWNER_DECISION.md), [план](PILOT_PLAN.md), [требования](../../architecture-revision/v1.0/TASK_MANAGER_REQUIREMENTS.md), [TM-R01](../../research/TM_R01_RESEARCH.md), регламент, AGENTS.
- P01 owner decision, R1 REPORT/XVD, исторический ARCH-QA, AITM v1.0/runtime v0.1.2, A01/A04/A06/A07, XVD; установить точные paths/ref.
- P02-A pinned 2c4e579f48c2030af5abda56eca566cd89c73a57: [REPORT](A/REPORT.md), [matrix](A/CAPABILITY_MATRIX.md), [read-only](A/evidence/READ_ONLY.md), [tests](A/evidence/TESTS_AND_USAGE.md). A принят с ограничениями: Projects BLOCKED, remote CRUD NOT RUN, 8 PR/0 Issues, fixture не remote proof.
- A2 pinned dc02dca9fa10de912011b79aeee3e1109294ec54: [ТЗ](P02_A2_TASK.md), [отчёт](A2/REPORT.md), [delta](A2/CAPABILITY_DELTA.md), [cleanup](A2/CLEANUP_STATUS.md), [access](A2/evidence/ACCESS_AND_USAGE.md), [readback](A2/evidence/READBACK.json), [export](A2/evidence/EXPORT_COVERAGE.json), [test matrix](A2/evidence/TEST_MATRIX.md), [freeze](A2/evidence/FREEZE.json), [checksums](A2/evidence/SHA256SUMS). A2 принят владельцем с ограничениями; эксперт обязан самостоятельно проверить заявленное покрытие по этим артефактам, а не принять PASS по заголовкам. Private evidence не запрашивать без отдельного разрешения; не публиковать его в PAIM. Демонстрацию не менять.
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

## 5. Обязательные уточнения по A2

| ID | Проверка | Наблюдение и вопрос эксперту |
|---|---|---|
| QA-A2-01 | Reconciliation | T01 после успешного create временно не найден; позиционная mutation exit 1 фактически изменила порядок. Проверить bounded retry, complete scoped read, known success vs uncertain, отсутствие гарантии CAS/idempotency/atomicity; предложить минимальный контракт без повторного create при 0/ambiguous/partial. |
| QA-A2-02 | State / acceptance | Built-in automation при close выставила Done; тестовая приёмка записана отдельно, T01 остаётся открыт, native dependency сохраняется. Проверить непротиворечивую проекцию Issue state, Project Status и owner acceptance/eligibility, конфликт UI/automation, право закрытия, единственный master каждого поля. Не считать synthetic acceptance доказательством автоматического исполнения. |
| QA-A2-03 | Chronology | Timeline содержит status/dependency/reopen, но не обнаружены отдельные события Priority/Date/position. Оценить минимальный журнал actor/time/version/reason/old-new/operation ID/result ref; границы прямых UI изменений, пропущенных событий и ретенции; не заявлять immutable audit. Сравнить native comments/версионированный Git/имеющийся runtime, не вводить отдельную БД без обоснования. |
| QA-A2-04 | Permissions | A без read:project; A2 стартовал с read:project, project добавлен и снят, стартовый набор A2 восстановлен. Проверить разницу baseline A/A2; происхождение read:project между этапами неизвестно. OAuth scope шире sandbox, repo ACL отдельно от Project ACL, owner only; T09 observer NOT RUN, assignment NOT RUN. Не менять scopes, не создавать actor, не утверждать независимую ACL проверку. |
| QA-A2-05 | Export / portability | TSV шесть колонок, нет Priority/Date/dependencies/archive/timeline; API snapshot содержит отдельные поля, unexpanded value nodes. Проверить полноту, различие export/view vs backup/restore, необходимость карты ID/ACL и migration gate; восстановление NOT RUN. |
| QA-A2-06 | Evidence | Проверить SHA256SUMS по доступным байтам (если нормализация строк — явно), frozen matrix/hash/time vs run chronology, trace T01–T11/FR, различать full/partial/NOT RUN. Отдельно проверить утверждения о нуле посторонних writes по доступному журналу; отсутствие независимого полного аудита не выдавать за доказательство. |
| QA-A2-07 | Product decision | Дать обоснованную рекомендацию adopt / adopt with conditions / defer / reject для project tracker, не production. Сопоставить минимальную конфигурацию и адаптер с альтернативами, остаточные risks и необходимые проверки до эксплуатации. Не требовать нового трекера при закрываемых малыми средствами gaps. |

### Обязательный выход для P02-B
По Q06 дать конкретные изменения к ТЗ B или обоснование отсутствия изменений: независимое извлечение P0/actions, одинаковый input/scope/gates, freeze holdout и separation, strict/semantic scoring, ready vs visible, failure/reconciliation boundaries, resource cap. Отделить проверку качества извлечения от remote tracker writes. Не менять ТЗ B и не запускать B в экспертной сессии; подготовка B выполняется ChatGPT после отчёта и рассмотрения.

## 6. Метод
1. Безопасно синхронизировать existing PAIM-ARCH, verify git status/remote/SHA/scope, read current instructions and sources.
2. Один независимый экспертный контекст; статически сверить документы, relevant code и A/A2 evidence. У каждого finding file:line/commit; distinguish inspected/reproduced/NOT RUN, severity, impact, minimal remedy, owner decision.
3. Проверить непротиворечивость доступа, фактическую историю, ограничения A2 и отсутствие выхода за sandbox; не запускать повторно remote smoke и не исправлять архитектуру в этой сессии.
4. Проверить критерии B и минимальную последовательность дальнейших работ. Рекомендовать только обоснованный следующий шаг.

## 7. Ограничения
Владелец уже принял A2 и разрешил запуск ARCH-QA. Повторное согласование scope не требуется. Только свежая независимая сессия Codex по pinned ТЗ. Демонстрационная доска и обе задачи сохраняются без изменений; закрытие/архивирование запрещены до отдельного решения. Existing subscription, один координатор, GPT-6.2 Sol Medium candidate, фактические model/effort/tier/quota фиксировать, UNKNOWN если недоступно. Без install/paid API/new rights/credentials/real data/remote mutations (кроме разрешённой публикации отчёта)/VPS/merge/deploy/Stage II. Не изменять исторические материалы, чужие файлы и visibility, не reset/force push. Не публиковать private raw logs/IDs/URLs/secrets. Read-only official docs допустимы. Не переисполнять эксперимент автоматически.

## 8. Проверки и критерии приёмки
Q01–Q07 и QA-A2-01–07 покрыты trace matrix; по каждой проверке указаны evidence и limits. Findings severity/impact/remedy, contradictions/missing evidence, native vs adapter vs gap. Ноль неразрешённых эффектов, $0 дополнительных расходов. Экспертный READY/READY WITH CONDITIONS/NOT READY только для следующего согласованного шага, не production. Итоговая оценка владельца. 

## 9. Отчётные материалы
`QA/ARCH_QA_REPORT.md`, `QA/TRACE_MATRIX.md`, `QA/FINDINGS.md`, `QA/USAGE.md`. Команды/exit codes/источники/ограничения/ресурсы. Commit/push только отчётных материалов в согласованной ветке, verify remote SHA/readback; без Drive.

## 10. Контрольные точки
A2 завершено, принято, QA разрешена → владелец передаёт pinned ссылку Codex → independent review → публикация → stop → ChatGPT анализирует заключение и готовит B → отдельное решение владельца о запуске B. Не запускать B/C/D автоматически.

# PAIM-P02-A2 — практическое испытание GitHub Issues + Projects

## 1. Паспорт
| Параметр | Значение |
|---|---|
| ID / версия | P02-A2 / 1.0 |
| Статус | PREPARED / NOT STARTED |
| Исполнитель | Codex CLI, один координатор |
| Среда | Windows, существующая PAIM-ARCH |
| Репозиторий отчёта | AABrovarnik/PAIM, feature/paim-p01 |
| Предлагаемый sandbox | AABrovarnik/PAIM-Tracker-Sandbox (новый Private, только synthetic) |
| Предлагаемый Project | PAIM Tracker Sandbox (owner AABrovarnik, Private) |
| Модель | существующая подписка, GPT-6.2 Sol Medium кандидат; фактический профиль фиксировать |
| Дополнительный бюджет | $0 |

Имена предложены автором, не создано и не утверждено к запуску. Project number/node ID определяется только после разрешённого создания. При совпадении имени с существующим объектом остановиться; не переиспользовать без разрешения.

## 2. Цель
Практически проверить native Issue/Project lifecycle, очередь, зависимости, статусы, сроки, хронологию, экспорт, доступы и связь результата с commit. Получить демонстрационную доску для владельца без разработки собственного Task Manager. GitHub остаётся кандидатом, не production.

## 3. Исходные данные
- [Решение владельца](OWNER_DECISION.md), [план](PILOT_PLAN.md), [регламент](../../REUSE_FIRST.md), root AGENTS.md.
- [P02-A report](https://github.com/AABrovarnik/PAIM/blob/2c4e579f48c2030af5abda56eca566cd89c73a57/docs/pilots/PAIM-P02/A/REPORT.md), [matrix](A/CAPABILITY_MATRIX.md), [remote smoke](A/REMOTE_SMOKE_PLAN.md), [access procedure](PROJECT_ACCESS_PROCEDURE.md).
- [Архитектурные требования](../../architecture-revision/v1.0/TASK_MANAGER_REQUIREMENTS.md), [TM-R01](../../research/TM_R01_RESEARCH.md). Использовать existing A01/A04/A07/PS03 только где применимо; не переписывать.

## 4. Требования
| ID | Требование |
|---|---|
| FR-01 | Private repo и отдельный Private Project, подтверждение visibility/ACL до добавления данных; не трогать PAIM #1–8 |
| FR-02 | Два синтетических Issues T01/T02, два Project items, stable logical ID и namespace, separate content/item IDs |
| FR-03 | Create/read/update/close/reopen/archive; assignee только разрешённому actor либо NOT RUN |
| FR-04 | Status, Priority, Date; ручная позиция независимо от priority и view sort; table/board/roadmap |
| FR-05 | T02 blocked by T01; DONE не acceptance, отдельное решение владельца симулируется как явно тестовое, без выдачи за реальную приёмку |
| FR-06 | Хронология actor/time/reason/version, timeline, snapshot, commit reference; выявить отсутствующие native события |
| FR-07 | Reconcile lost response: exact logical ID + scoped complete read до повторной записи; не заявлять API idempotency/CAS без доказательства |
| FR-08 | Export всех доступных страниц и TSV вида (если доступно), сравнить поля/order/archive/relations/history; полное восстановление не заявлять |
| FR-09 | Отдельные права repo/Project/linked content, read-only observer при наличии разрешённого actor; credentials не раскрывать |
| FR-10 | Сохранить демонстрацию для ознакомления владельца, без удаления; безопасно закрыть тестовые Issues и архивировать items только после фиксации живого состояния и просмотра владельцем |

## 5. План исполнения
1. **G0:** Получить отдельное подтверждение владельца на точные имена, scope read:project/project, создание repo/Project и ограниченные writes. Подготовка не является запуском. Проверить git status/remote/SHA, безопасно синхронизировать PAIM-ARCH, не reset/force.
2. **G1:** Процедура доступа, только нужные права. Проверить active account, existing tools, subscription/rate limits, no extra cost. Сначала read-only, при отказе BLOCKED.
3. **G2:** Создать только новый private sandbox и private Project после G0. Проверить IDs, visibility, linked repos, permissions, automation/webhooks/notifications до создания карточек. Если невозможно подтвердить private или отсутствие нежелательных эффектов, остановить записи и сообщить состояние; не менять посторонние настройки. Создать минимальный синтетический README/commit в sandbox для ссылки на результат; никаких данных из PAIM.
4. **G3:** Создать два Issues и добавить их к Project. Поля, позиции, зависимости, lifecycle, test acceptance, result link; на каждом шаге прочитать фактический результат. Максимум два Issues, одна dependency, два item, три custom fields Status/Priority/Date (использовать существующие), один тестовый результат. Не создавать duplicate issue после неопределённого ответа. Проверить доступные views; если API не поддерживает создание представлений, отметить ограничение и дать ссылку на native UI, не имитировать результат. 
5. **G4:** Read-back, history/TSV/export/permissions, сравнение с frozen test matrix. Сохранить board в демонстрационном состоянии; зафиксировать snapshot до cleanup. Дать владельцу private URL в чате или доступном ему private контуре, не публиковать private links/IDs/raw logs в public PAIM. Отдельный cleanup после просмотра: закрыть два тестовых Issue, архивировать два item; не удалять. Снятие добавленных scopes по утверждённой процедуре после окончания разрешённых операций.
6. **G5:** Отчёт и sanitized evidence в PAIM; commit/push только разрешённой документации, проверить remote SHA/readback. Остановиться. ARCH-QA и B не запускать.

## 6. Ограничения
Только согласованные sandbox IDs и синтетика. Никаких реальных писем/задач/календарей/Telegram, VPS, новых сервисов, install, paid API, покупок, публичной доски, изменения основной visibility, merge/deploy, Stage II, destructive delete, новых аккаунтов/приглашений без отдельного разрешения. Не менять чужие Issues/PR/Projects. Не публиковать токены, private names/IDs/links, персональные данные. Broad OAuth scope не является разрешением на другие объекты. Внешние действия возможны только после G0; при неизвестной оплате/ACL/automation/coverage/response остановка и reconciliation. Не повторять create вслепую.

## 7. Тестирование
| ID | FR | Проверка | Ожидаемый результат |
|---|---|---|---|
| T01 | 01,09 | Repo/Project visibility, actor, ACL | Оба private, права проверены раздельно |
| T02 | 02,03 | Два create/read/add | Два distinct IDs и два item, no duplicate |
| T03 | 03,04 | Update fields, close/reopen, optional assignee | Readback подтверждает изменения |
| T04 | 04 | Order vs priority/sort, views | Различие наблюдается, unsupported views NOT RUN |
| T05 | 05 | Dependency, blocked, DONE/review, simulated accepted | Native graph + PAIM policy различены |
| T06 | 06 | Timeline and result commit | Source/actor/time observed или явно missing |
| T07 | 07 | Симуляция потери известного успешного ответа | Scoped read возвращает прежний ID, ноль повторных create |
| T08 | 08 | Pagination/export/TSV | Состав и пробелы экспорта зафиксированы |
| T09 | 09 | Read-only observer | Read разрешён, write отказан при разрешённой проверке; иначе NOT RUN |
| T10 | 10 | Demo snapshot, later close/archive | History retained; cleanup NOT RUN до просмотра |
| T11 | 01–10 | Scope/side effects/budget | Ноль неразрешённых writes, утечек, дополнительных расходов |

T07 не создавать искусственный timeout с неизвестным исходом. Внешние negative-write пробы только на тестовом объекте после разрешения observer scope; отсутствие второго actor не замещать локальной симуляцией.

## 8. Критерии приёмки
AC-01: FR/T mapped, фактически выполненное подтверждено readback, distinct IDs, timestamp и status. AC-02: hard safety gates T01/T11 соблюдены; любой violation stop/report. AC-03: отсутствующие функции, ACL/export/history gaps и NOT RUN/BLOCKED указаны, без blanket PASS. AC-04: $0 дополнительных расходов, фактическая телеметрия отдельно от UNKNOWN координатора. AC-05: рабочая демонстрация и доступ владельца подтверждаются фактически; если заблокировано — partial. AC-06: отчёт на GitHub с проверкой SHA, owner review. GitHub выбирается окончательно только решением владельца после экспертизы.

## 9. Отчётность
`A2/REPORT.md`, `A2/CAPABILITY_DELTA.md`, `A2/evidence/` (sanitized inputs/readback, test matrix, lifecycle/chronology, permission/visibility flags, usage, checksums), `A2/CLEANUP_STATUS.md`. Полные приватные evidence остаются в sandbox/локальной разрешённой среде; публичный отчёт содержит только безопасные агрегаты/псевдонимы. Отметить, какие native функции подтверждены и какие требуют тонкого адаптера/журнала. Команды, exit codes, источники, UNKNOWN/NOT RUN, токены/квота/время/расходы. Не дублировать в Drive.

## 10. Контрольные точки
G0 owner launch → G1 read → G2 private/ACL → G3 bounded writes → G4 verification/demo → G5 report/stop. Cleanup и rollback scopes только в пределах разрешённого плана; если pending, сообщить владельцу. После A2 — рассмотрение владельцем, затем отдельный запуск ARCH-QA. P02-B после экспертизы. 

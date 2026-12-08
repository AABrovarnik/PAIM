# TM-R01 — кабинетное исследование Task Manager & Tracker

2026-12-08. Источники: официальная документация, read-only GitHub metadata текущего PAIM. Установки, аккаунты, API-мутации, MCP smoke tests и сравнение реального UX НЕ выполнялись. Оценка возможностей продукта не означает наличие полномочий в текущем коннекторе.

| Кандидат | CRUD / очередь / история | Интеграции | Стоимость и ограничения |
|---|---|---|---|
| GitHub Issues + Projects | issue CRUD (закрытие/архивирование предпочтительно), custom fields/priority, Project item order, dependencies/subissues, timeline/comments, board/table/roadmap | REST Issues, GraphQL Projects, официальный MCP с toolset Projects; текущий ChatGPT GitHub connector имеет issue create/update/read/comments, отдельные Projects/GraphQL tools не обнаружены | Free доступен, $0 добавочных при достаточных правах/лимитах; account/feature entitlement и Project access проверить; public PAIM не для личных данных; история не полноценный immutable audit |
| Plane | work items CRUD/archive, priority/sort_order, dependencies, activity, views, external_source/id upsert API | REST, официальный MCP; проверить версию и edition parity | Free/Community доступны; self-hosting требует ресурсов, backup/upgrade, некоторые функции платные; API/история/права не проверены |
| OpenProject | work packages, status, priority, assignee, relations, activity, planning/Gantt | API v3; MCP write возможности указаны для Enterprise add-on, не считать бесплатными | Community free, собственный сервер и сопровождение; платные расширения исключить |
| Google Tasks | basic CRUD, position/move, limited statuses, subtasks, no rich tracker history/dependency workflow | REST, документирован MCP (ID отличаются от REST); доступность в данной среде неизвестна | существующий organizer P01, без нового сервера, REST due date без точного времени; не лучший project execution tracker |

Оценка 0–10: функциональность 30%, интеграции 25%, простота для текущего PAIM 20%, совокупная стоимость 15%, безопасность/переносимость 10%. Субъективные баллы, не результаты измерения; безопасность оценивает пригодность в предполагаемой конфигурации, hard gate конфиденциальности отдельно.
| Кандидат | F | I | S | C | P | Взвешенный балл |
|---|---:|---:|---:|---:|---:|---:|
| GitHub | 9 | 10 | 10 | 9 | 5.5 | 9.1 |
| Plane | 9 | 9 | 7 | 8 | 6.5 | 8.2 |
| OpenProject | 9 | 8 | 6 | 8 | 7 | 7.8 |
| Google Tasks | 3 | 6 | 9 | 8 | 5 | 5.9 |

GitHub лидирует из-за уже настроенного обмена, нативной связи issue/commit/PR и отсутствия новой инфраструктуры; балл интеграций относится к документированным API, а не фактическим правам Projects. Plane резерв при необходимости отдельного self-hosted tracker; OpenProject для более тяжёлого PM; Google Tasks сохранить для личного organizer. Оценки пересмотреть после smoke test. Ни один кандидат не доказал пригодность для production или безопасного хранения персональных данных.

Фактический read-only GitHub API: AABrovarnik/PAIM private=false, has_issues=true, has_projects=true; issues list вернул 8 открытых исторических issues #1–8, не изменять их. has_projects не доказывает доступ к конкретной Projects v2 доске. Не создавать доску/issue до разрешения P02. Доступ к GitHub репозиторию подтверждён, MCP server upstream не установлен/проверен. При отсутствии Projects API использовать Issues + простой label/priority/order view как ограниченный вариант, не выдавать за полноценный трекер.

Источники (проверено 2026-12-08):
- https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/about-projects
- https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects
- https://docs.github.com/en/rest/issues
- https://docs.github.com/en/graphql/reference/projects
- https://github.com/github/github-mcp-server
- https://github.com/pricing
- https://developers.plane.so/api-reference/v2/work-items/overview
- https://developers.plane.so/api-reference/v2/work-items/upsert-work-item
- https://developers.plane.so/api-reference/v2/work-item-dependencies/overview
- https://developers.plane.so/dev-tools/mcp-server
- https://developers.plane.so/self-hosting/editions-and-versions
- https://www.openproject.org/community-edition/
- https://www.openproject.org/docs/api/endpoints/work-packages/
- https://www.openproject.org/blog/openproject-17-8-release/ (MCP Enterprise add-on)
- https://developers.google.com/workspace/tasks/reference/rest/v1/tasks
- https://developers.google.com/workspace/tasks/reference/mcp/tools_list/create_task

# A1 · фактические проверки доступа

Среда Windows, Git 2.56.1.windows.2, GitHub CLI 2.93.0, существующая активная keyring-сессия для владельца публичного репозитория. Сохранены только необходимые состояния и агрегаты. Полномочия и токены не менялись. Git и GitHub API прочитаны отдельно.

| Команда / инструмент | Exit | Наблюдение |
|---|---:|---|
| `git fetch origin`, `git merge --ff-only origin/feature/paim-p01` | 0, 0 | Исходный `1972839` → `5be76d2c838665818a7be121d9fb548a28caa354`. Ветка `feature/paim-p01`, remote `AABrovarnik/PAIM`, рабочее дерево чистое перед испытаниями |
| `gh --version` внутри базового sandbox | 1 | Локальный конфиг недоступен в sandbox. Разрешённый вызов вне sandbox дал версию, без установки |
| `gh auth status --hostname github.com`, `gh project --help` | 0, 0 | Авторизация уже существует. `read:project` и `project` отсутствуют. Команды `project list/view/field-list/item-list` установлены |
| `gh api repos/AABrovarnik/PAIM` | 0 | `private=false`, `visibility=public`, `has_issues=true`, `has_projects=true`, owner type User. У репозитория отражены `pull/push/triage/maintain/admin=true` для текущего gh; отдельная операция записи Issue не испытана |
| `gh api --paginate 'repos/AABrovarnik/PAIM/issues?state=all&per_page=3'` | 0 | Страницы 3, 3, 2. Все 8 записей №1–8 открыты, имеют node ID и объект `pull_request` с URL. Это совместимый список Issues и PR. Названия, тела, логины участников и ID не сохранены |
| `gh api --method GET search/issues -f 'q=repo:AABrovarnik/PAIM is:issue'` | 0 | `total_count=0`, `incomplete_results=false`. Независимая сверка типа подтверждает поправку к TM-R01 |
| `gh api repos/AABrovarnik/PAIM/issues/1` | 0 | №1 — PR в общем REST Issue endpoint, open, числовой и node ID присутствуют. Поле `updated_at` есть |
| `gh api 'repos/AABrovarnik/PAIM/issues/1/timeline?per_page=10'` | 0 | 5 событий, типы `committed` и `cross-referenced`; actor и created_at одновременно заполнены у 1 из 5 |
| `gh api 'repos/AABrovarnik/PAIM/issues/1/comments?per_page=10'` | 0 | 0 комментариев |
| `gh api 'repos/AABrovarnik/PAIM/issues/1/dependencies/blocked_by?per_page=10'` и `…/dependencies/blocking?per_page=10` | 0, 0 | Пусто в обоих направлениях |
| `gh api 'repos/AABrovarnik/PAIM/issues/1/sub_issues?per_page=10'` | 0 | Пусто |
| `gh api graphql -f query=<introspection>` | 0, 0 | `ProjectV2Item` содержит `id/fullDatabaseId/content/isArchived/updatedAt`. `Repository` содержит `projectsV2`. Layouts BOARD/TABLE/ROADMAP, типы полей ASSIGNEES, TEXT, SINGLE_SELECT, MULTI_SELECT, NUMBER, DATE, ITERATION и системные типы. Вторая проверка нашла операции add/archive/unarchive/delete item, update/clear field и update position, а также deleteIssue/updateIssue и linkProjectV2ToRepository |
| `gh project list --owner AABrovarnik --limit 5 --format json` | 1 | Требуется `read:project`, доски не перечислены |
| `gh api graphql -f query=<repository.projectsV2 / user.projectsV2>` | 1 | `INSUFFICIENT_SCOPES`. Запрос разрешал только агрегаты, наличие следующих страниц и flags public/closed у связанных досок. Конкретные Project, visibility, fields/items и pagination недоступны |
| `gh api -H 'X-GitHub-Api-Version: 2026-03-10' 'users/AABrovarnik/projectsV2?per_page=5'` | 1 | HTTP 404. REST не подтвердил доступ и сам по себе не устанавливает отсутствие досок |
| `gh api rate_limit` | 0 | Наблюдалось REST 4928 → 4924 из 5000 и GraphQL 4997 → 4994 из 5000 до и после исправленных probes. Общая квота учётных данных, срез до дополнительных REST проверок |

Первая попытка `--paginate --slurp --jq` отклонена CLI, exit 1. Итоговая выгрузка применяла фильтр отдельно к каждой странице. Первый introspection запрашивал три `__Type.fields` и получил `INTROSPECTION_LIMIT_EXCEEDED`, exit 1. Разбиение на две read-only операции дало exit 0. Ответы этих двух неуспешных диагностических вызовов не используются для вывода о доступе.

Граница коннектора ChatGPT проверена отдельно. В этой сессии доступны `get_repo`, `fetch_issue`, `list_recent_issues`, `search_issues`, `fetch_issue_comments`; в каталоге также есть `create_issue`, `update_issue`, `add_comment_to_issue`, assignee/label tools. `get_repo(AABrovarnik/PAIM)` и `fetch_issue(PAIM,1)` возвратили структурированный ответ с `isError=false`. Записей через коннектор не выполнялось. Ни Projects v2 tools, ни универсальный GraphQL endpoint в активном каталоге не обнаружены. Upstream GitHub MCP с Projects документирован, отдельный сервер в этой сессии не подключался. Результаты CLI не засчитываются как возможности коннектора. [GitHub MCP upstream](https://github.com/github/github-mcp-server) · [О различии PR и Issues в REST](https://docs.github.com/en/rest/issues/issues) · [Projects REST](https://docs.github.com/en/rest/projects)

### GraphQL read-only queries

```graphql
query {
  item: __type(name: "ProjectV2Item") { fields { name } }
  field: __type(name: "ProjectV2FieldType") { enumValues { name } }
  view: __type(name: "ProjectV2ViewLayout") { enumValues { name } }
  repository: __type(name: "Repository") { fields { name } }
}
query {
  mutation: __type(name: "Mutation") { fields { name } }
}
query {
  repository(owner: "AABrovarnik", name: "PAIM") {
    viewerPermission
    projectsV2(first: 5) {
      totalCount
      pageInfo { hasNextPage }
      nodes { public closed }
    }
  }
  user(login: "AABrovarnik") {
    projectsV2(first: 1) { totalCount pageInfo { hasNextPage } }
  }
}
```

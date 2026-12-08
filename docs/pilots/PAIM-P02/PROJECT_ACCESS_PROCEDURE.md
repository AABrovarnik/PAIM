# PAIM-P02-A2 — процедура минимальных полномочий GitHub Projects

## 1. Паспорт и основание
Статус: PREPARED / NOT EXECUTED. В P02-A существующий GitHub CLI 2.93.0 с keyring авторизацией владельца читал REST и GraphQL schema; project list и projectsV2 read вернули INSUFFICIENT_SCOPES, read:project/project отсутствовали. REST 404 не доказывает отсутствие доски. [Доказательства A](https://github.com/AABrovarnik/PAIM/blob/2c4e579f48c2030af5abda56eca566cd89c73a57/docs/pilots/PAIM-P02/A/evidence/READ_ONLY.md).

## 2. Разрешения и риск
| Этап | Минимум для выбранного CLI OAuth пути | Граница |
|---|---|---|
| Чтение Projects | read:project | Все доступные владельцу Projects, не только sandbox |
| Изменение Projects | project | Queries + mutations; широкое разрешение, не sandbox-only |
| Создание private repo и Issue writes | имеющееся repo permission + роль владельца | Проверить фактический доступ к новому sandbox, не добавлять широкие scopes наугад |
| Read-only observer | отдельный разрешённый actor/credential с read-only ACL | Не считать отсутствие вызова write доказательством отказа |

Не запрашивать admin:org, delete_repo, workflow или новые права сверх необходимого. Fine-grained PAT для Projects личного аккаунта имеет ограничения; не считать его автоматически эквивалентным user Project GraphQL. Для долгосрочной эксплуатации отдельно оценить scoped GitHub App/организационный контур; сейчас не создавать app, PAT, второй аккаунт или новый сервис. Не передавать токены в чат, Git, командные аргументы, evidence. Не выводить gh auth token, не сохранять raw auth status. OAuth browser confirmation делает владелец, не агент. Существующие scopes могут быть широкими; увеличение прав требует явного согласия на этот риск. Системный контроль sandbox IDs необходим, но не криптографическая изоляция OAuth.

## 3. Пошаговая процедура после разрешения
1. Codex preflight: gh --version, gh auth status --hostname github.com (вывести только безопасный итог), проверить active account AABrovarnik, наличие env overrides GH_TOKEN/GITHUB_TOKEN без значений, исходные scopes и repo/Project permissions. Не менять авторизацию при неожиданном аккаунте, env override, отсутствии keyring или неизвестном источнике credential.
2. Если read:project/project отсутствуют и владелец разрешил read scope:
```powershell
gh auth refresh --hostname github.com --scopes read:project
gh project list --owner AABrovarnik --limit 5 --format json
```
Вторая команда выполняется с фильтрацией вывода внутри процесса; в evidence только факт доступности/число/ошибки, без названий и данных чужих досок. Для полной scoped проверки использовать pagination. Проверить успех и остановиться при отказе. Не считать scope доказательством доступа к каждому объекту.
3. Перед A2 remote writes, только при отдельном точном разрешении owner на sandbox и project scope:
```powershell
gh auth refresh --hostname github.com --scopes project
```
Не запрашивать повторно, если уже доступно. Проверить scopes/actor и фактическую видимость/роль. Создание sandbox только по утверждённым именам, отдельный private repo и private Project. Не трогать основной PAIM или чужие доски.
4. После A2 снять только добавленные в этом эксперименте права (не удалять исходные), если владелец разрешил возврат исходных scopes:
```powershell
gh auth refresh --hostname github.com --remove-scopes project,read:project
```
Команда приведена для случая, когда оба scopes отсутствовали до запуска и были добавлены; фактический список составить из наблюдаемой разницы. Проверить фактический результат, не утверждать автоматический отзыв других credentials. При необходимости владелец подтверждает браузер. Если scope removal не поддерживается/не удался, явно сообщить остаточный риск и предложить отзыв OAuth в настройках GitHub только отдельным решением (может нарушить действующую работу CLI). Не выходить из существующего аккаунта и не отзывать исходные права автоматически.

## 4. Критерии
Read gate: list/GraphQL scoped query success, pagination/access/visibility observed, no mutation. Write gate: отдельно разрешённый scope, точные repo/Project IDs, private visibility и отсутствие посторонних automation/notifications. Если проверка невозможна, BLOCKED, не обходить. Документировать безопасные статусы, не secrets. При невозможности отдельного read-only observer — NOT RUN, не выдумывать второго actor.

## 5. Источники (проверены 08.12.2026)
- https://cli.github.com/manual/gh_auth_refresh
- https://cli.github.com/manual/gh_project
- https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects
- https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens
- https://docs.github.com/en/issues/planning-and-tracking-with-projects/managing-your-project/managing-access-to-your-projects

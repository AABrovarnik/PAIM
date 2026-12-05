# Матрица источников истины

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

Предложение к ADR-05. PAIM владеет единым логическим реестром ссылок/состояний своих сущностей, а не вторым master всех provider objects. Один SoT per object/field; внешние записи запрещены в пилоте.
| Объект/поле | SoT | PAIM хранит | Конфликт/отзыв |
|---|---|---|---|
| Письмо / тело / дата | provider mail | stable ref, hash, approved excerpt, observation | stale/partial; не менять письмо |
| Внешняя задача title/status/due | выбранный organizer (Google Tasks кандидат, не утверждён) | ref/version/cache | provider wins для своего поля, показать конфликт; read-only |
| Локальное поручение/обязательство | PAIM после подтверждения владельца | собственный ID/state/version/evidence | не создавать вторую внешнюю копию автоматически |
| Внешнее событие | selected provider calendar | ref/interval/version/cache | не корректировать слот без согласия |
| Внутренний план/priority override | PAIM | plan/policy/snapshot | владелец подтверждает; не меняет provider due |
| Напоминание, subscription, delivery | PAIM Core; provider receipt для факта доставки | schedule/occurrence/revision/outbox/receipt | uncertain reconcile, cancel on revocation |
| Git project state | GitHub ref/commit/PR | refs and observations | PR ≠ merge; branch pinned |
| Preferences/memory | PAIM owner-confirmed registry | value/provenance/version | conflicting candidate requires owner |
| Documents | approved original repository/files | version/hash/ref/index | derived cache not SoT |
| Evidence and approvals | PAIM | scoped provenance, decisions, lifecycle | revocation invalidates dependent use |
Выбор organizer остаётся открытым: один для пилота после сравнения capability, recurrence, export, price, usability. Не смешивать deadline/date-only, meeting interval, time block, check_at и scheduled_at. Cross-source duplicate = review, не auto merge. Tombstone предотвращает повторный импорт удалённого. Authority map versioned; change requires owner approval.

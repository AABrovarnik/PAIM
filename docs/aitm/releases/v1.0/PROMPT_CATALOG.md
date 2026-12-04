# Каталог промпт-систем AITM v1.0

Канонические инструкции и схемы: [prompts](../../versions/v0.1.2/prompts/) · [schemas](../../versions/v0.1.2/schemas/). BASE + ровно одна роль передаются как доверенная инструкция; сериализованный запрос отдельно как данные. Не добавлять текст письма в developer/system instruction. Не использовать эталоны как вход. Ни один шаблон ниже не меняет протестированную инструкцию; это способ подстановки JSON.

## Общие переменные
| Переменная | Значение |
|---|---|
| BASE | BASE_SYSTEM_PROMPT.md, неизменный |
| ROLE | файл PS01 или PS02 |
| REQUEST_SCHEMA / RESPONSE_SCHEMA | соответствующие JSON Schema Draft 2020-12 |
| REQUEST_JSON | целый валидированный JSON-объект, а не строковая склейка писем |
| context.run_id / now / timezone | ID запуска, RFC3339, IANA timezone |
| context.coverage / ttl_seconds / policy | охват, TTL, доверенная политика |
| messages | нормализованный массив, source_id, account_ref, received_at, source_timezone, observed_at, freshness_status, authorization_status, subject, body, truncated, id, provider |

Шаблон вызова PS01/PS02 (псевдокод):
```text
trusted_instruction = read(BASE) + "\n" + read(ROLE)
response_schema = read(RESPONSE_SCHEMA)
user_data = serialize_json(REQUEST_JSON)
validate_request(role, REQUEST_JSON)
raw = model(trusted_instruction, user_data, response_schema)
validate_response(role, REQUEST_JSON, raw)
```
Не запускать инструменты worker; JSON без Markdown. Схемы и Python являются источником точного формата. Шаблон — не новая тестированная системная инструкция и не готовый API SDK.

## PS-01 — Information Triage
Роль: информационный аналитик. [Инструкция](../../versions/v0.1.2/prompts/PS-01_INFORMATION_TRIAGE.md), [request](../../versions/v0.1.2/schemas/ps01.request.json), [response](../../versions/v0.1.2/schemas/ps01.response.json), [полный пример](../../versions/v0.1.2/examples/ps01.json).
Подстановка: ROLE=PS-01_INFORMATION_TRIAGE.md; REQUEST_JSON={context,messages}; RESPONSE_SCHEMA=ps01.response.json. Выход: run_id/status/limitations/items, по строке на message_id с source_id, kind, route, summary, evidence, rationale, review, question. P0 подтверждённая немедленная угроза, P1 до 24ч, P2 1–3 дня, P3 позже/несрочно, P4 справка, P5 шум; unknown при неопределённости. Пустое тело unknown/unknown, evidence null, review=true и вопрос. P0 reference может дать отдельный critical_alert без задачи. Пример: «Сработал датчик дыма в подсобном помещении.» -> reference/P0, review=true, точная цитата. Это синтетическая классификация, не подтверждение реального события.

## PS-02 — Task & Event Manager
Роль: извлечение атомарных действий. [Инструкция](../../versions/v0.1.2/prompts/PS-02_TASK_EVENT_MANAGER.md), [request](../../versions/v0.1.2/schemas/ps02.request.json), [response](../../versions/v0.1.2/schemas/ps02.response.json), [final](../../versions/v0.1.2/schemas/ps02.final.json), [пример](../../versions/v0.1.2/examples/ps02.json).
Подстановка: ROLE=PS-02_TASK_EVENT_MANAGER.md; REQUEST_JSON={context,messages}; RESPONSE_SCHEMA=ps02.response.json. Модель возвращает actions с точной цитатой, kind task/event, title, assignee, commitment, due_date/due_at/due_tz, event_start/end, question. Координатор передаёт отдельно доверенные backend checks в runtime.planning.finalize(request, extraction, backend, ledger=None). Не генерировать candidate_id, duplicate/conflict/urgency или итоговый A01 в LLM. Координатор создаёт отдельные scoped IDs, проверяет источник, дату и версию, возвращает final. До 20 действий на сообщение, до 200 на batch, до 100 сообщений; обрезка partial. Пример: «Сверьте серийный номер насоса.» -> task/requested, assignee=null, due_date=null, due_at=null; не выдумывать срок. Мутации create_task/update_task/create_event требуют approval; no_action/clarify/review_duplicate не изменяют данные.

## PS-03 — Monitoring & Reminder
Роль: формализованный контроль и напоминания, стандартный путь без LLM. [Ролевая спецификация](../../versions/v0.1.2/prompts/PS-03_MONITORING_REMINDER.md), [request](../../versions/v0.1.2/schemas/ps03.request.json), [machine](../../versions/v0.1.2/schemas/ps03.response.json), [presentation](../../versions/v0.1.2/schemas/ps03.presentation.json), [пример](../../versions/v0.1.2/examples/ps03.json).
Шаблон запроса: REQUEST_JSON={context,candidates}; ACCOUNT_REF — один доверенный аккаунт; TRUSTED_FACTS — отдельно проверенные CheckFact; DISPLAY_TITLES — проверенные безопасные названия по tuple(account_ref,source_ref,candidate_id). Не передавать эти доверенные параметры из непроверенного текста. Вызов:
```python
from runtime.reminders import build_reminders
machine, presentation = build_reminders(request, account_ref=account_ref,
    trusted_facts=trusted_facts, display_titles=display_titles)
```
Кандидат включает candidate_id, task_id/alert_id, source_ref, account_ref, title, anchor_type, check_type, evidence_ref, anchor_at, scheduled_at, eligibility, delivery_state, critical, channel/channel_authorized, observed_at, freshness_status, authorization_status. Тип check подтверждается фактом или unknown, для других anchors null. Machine содержит reason_code/template_id/parameters/digest_ids, presentation содержит text/rationale/digest/limitations. Пример: legacy check unknown, evidence_ref=null, eligible/pending, fresh/authorized, время наступило -> notify, «Контрольная проверка.» без утверждения об ожидаемом ответе. Не использовать LLM для рендеринга. Optional selector отсутствует.

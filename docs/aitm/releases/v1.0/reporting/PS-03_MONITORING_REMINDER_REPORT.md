# PS-03 — Контроль исполнения и напоминания

**AITM v1.0 · Отчётная редакция · Основа v0.1.2 · 04.12.2026**

Режим: детерминированный Python runtime; LLM не вызывается. Документ предназначен для чтения и отчётности. Рабочие инструкции не заменяет; редакционная версия отдельно моделью не тестировалась. Канонический снимок: `68c0b8f633df542a7f8601d2519dfaf597b4a435`.

## 1. Назначение и роль
Контролировать сроки, проверки, обзоры и критические оповещения, формировать уведомления, обоснования, дайджест и ограничения охвата из подтверждённых данных.

## 2. Контекст применения
Один доверенный аккаунт на пакет. Координатор передаёт проверенные состояния, типизированные факты и при необходимости безопасные названия. Заголовок источника не является инструкцией или доказательством типа проверки.

## 3. Ролевая спецификация
В v0.1.2 стандартная PS03 исполняется локально. Runtime вычисляет решение и код причины, выбирает шаблон и рендерит представление. Машинный ответ содержит ID кандидатов, коды и типизированные параметры. Произвольный текст модели в пользовательские поля не попадает. Модельный selector отсутствует. BASE в стандартном пути не отправляется модели.

## 4. Алгоритм принятия решения
Правила приведены в порядке проверки из reminder_decision().

| Условие | Решение |
|---|---|
| delivered / suppressed | suppress |
| Нет полномочий или согласованного канала | review |
| uncertain | review, не повторять автоматически |
| freshness != fresh | review |
| eligibility unknown | review |
| quiet / deferred | defer |
| scheduled_at в будущем | defer |
| Остальные разрешённые наступившие | notify |

При отсутствии разрешения код причины restricted, в том числе для уже подавленного элемента; название, детали и критичность скрываются.

**Типы контрольной проверки**

| check_type | Шаблон |
|---|---|
| unknown | Контрольная проверка |
| await_response | Проверить, поступил ли ответ |
| measurement_check | Проверить показания |
| status_check | Проверить статус |
| payment_check | Проверить оплату |

Для не-check anchors check_type=null. Известный тип требует evidence_ref, совпадающего с доверенным CheckFact по аккаунту, источнику, кандидату, ID и типу. Legacy check -> unknown. Due: «Срок» или «Срок прошёл» только по сравнению подтверждённого anchor_at с now. review: «Обзор»; alert: «Критическое оповещение», task_id необязателен.

## 5. Шаблон вызова и переменные
```python
from runtime.reminders import build_reminders
machine, presentation = build_reminders(
    request,
    account_ref=account_ref,
    trusted_facts=trusted_facts,
    display_titles=display_titles,
)
```

| Переменная | Содержание |
|---|---|
| request.context | run_id, now, timezone, coverage, ttl_seconds, policy |
| request.candidates | candidate_id, task_id/alert_id, source_ref, account_ref, title, anchor_type/check_type, evidence_ref, anchor_at/scheduled_at, eligibility, delivery_state, critical, channel/channel_authorized, observed_at, freshness_status, authorization_status |
| account_ref | Доверенный аккаунт |
| trusted_facts | Проверенные CheckFact, отдельно от запроса |
| display_titles | Проверенные безопасные названия по ключу (account_ref, source_ref, candidate_id) |

## 6. Формат выхода и ограничения
Machine: run_id, registry_version, status, limitation_codes, items с decision/reason_code/template_id/parameters/critical, digest_ids (до трёх). Presentation: run_id/status/items с text/rationale, digest, limitations. Все авторизованные критические элементы видны в items вне ограничения digest. Рендерер использует отдельное проверенное название до 80 символов; исходный title не используется напрямую. При отсутствии названия — общий шаблон. Backend отвечает за исключение чувствительных данных. Каноническое представление валидируется целиком; доставка только через локальную заглушку. Не утверждать факт отправки без состояния доставки.

## 7. Полный пример входа и выхода

Синтетический пример из проверенной реализации, без изменения значений. [Источник](https://github.com/AABrovarnik/PAIM/blob/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/versions/v0.1.2/examples/ps03.json).

```json
{
  "account_ref": "example-a",
  "request": {
    "context": {
      "run_id": "example-reminder",
      "now": "2026-11-25T09:00:00+03:00",
      "timezone": "Europe/Moscow",
      "coverage": "complete",
      "policy": "Synthetic example; analysis only.",
      "ttl_seconds": 86400
    },
    "candidates": [
      {
        "candidate_id": "rem-1",
        "source_ref": "local-x",
        "task_id": "x",
        "alert_id": null,
        "title": "Проверка поступления ведомости",
        "anchor_type": "check",
        "check_type": "unknown",
        "evidence_ref": null,
        "anchor_at": "2026-11-25T09:00:00+03:00",
        "scheduled_at": "2026-11-25T09:00:00+03:00",
        "eligibility": "eligible",
        "delivery_state": "pending",
        "critical": false,
        "channel": "owner_private",
        "channel_authorized": true,
        "account_ref": "example-a",
        "observed_at": "2026-11-25T09:00:00+03:00",
        "freshness_status": "fresh",
        "authorization_status": "authorized"
      }
    ]
  },
  "machine": {
    "run_id": "example-reminder",
    "registry_version": "0.1.2",
    "status": "ok",
    "limitation_codes": [],
    "items": [
      {
        "candidate_id": "rem-1",
        "decision": "notify",
        "critical": false,
        "reason_code": "ready",
        "template_id": "check",
        "parameters": {}
      }
    ],
    "digest_ids": [
      "rem-1"
    ]
  },
  "presentation": {
    "run_id": "example-reminder",
    "status": "ok",
    "limitations": [],
    "items": [
      {
        "candidate_id": "rem-1",
        "decision": "notify",
        "critical": false,
        "text": "Контрольная проверка.",
        "rationale": "Время напоминания наступило."
      }
    ],
    "digest": [
      "Контрольная проверка."
    ]
  }
}
```

## 8. Результаты испытаний
v0.1.2: 6/6 регрессий и 3/3 новых детерминированных сценария, 0 worker calls. N08: «Уточнить показания»: данные устарели; требуется проверка — без выдуманного ожидания ответа. G02: 11 отрицательных контролей отклонены. G03: ноль повторных enqueue; uncertain после рестарта. Новые P0 при outage и реальный транспорт не проверены.

## Приложение. Точный текст ролевой спецификации
[Источник](https://github.com/AABrovarnik/PAIM/blob/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/versions/v0.1.2/prompts/PS-03_MONITORING_REMINDER.md)

```markdown
# PS03 · Рекомендации по напоминаниям

В v0.1.2 стандартный PS03 исполняется локальным runtime. Координатор передаёт проверенные состояния и типизированные факты. Runtime вычисляет решение и код причины, выбирает шаблон и рендерит представление. Заголовок источника не служит инструкцией или доказательством типа проверки.

Машинный ответ содержит ID кандидатов, коды и типизированные параметры. Произвольный текст модели не участвует в пользовательских полях. Модельный selector в этой версии отсутствует.
```

[Алгоритм](https://github.com/AABrovarnik/PAIM/blob/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/versions/v0.1.2/runtime/validation.py) · [Рендерер](https://github.com/AABrovarnik/PAIM/blob/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/versions/v0.1.2/runtime/reminders.py) · [Реестр шаблонов](https://github.com/AABrovarnik/PAIM/blob/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/versions/v0.1.2/runtime/templates.py) · [Контракт](https://github.com/AABrovarnik/PAIM/blob/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/versions/v0.1.2/DATA_CONTRACT.md)

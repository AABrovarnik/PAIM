# Интеграционный профиль — PAIM / OpenClaw / Google

Проектная схема, не подтверждённая реальным подключением. [Канонический контракт](../../versions/v0.1.2/DATA_CONTRACT.md), [MCP](../../versions/v0.1.2/MCP_INTEGRATION.md), [runtime](../../versions/v0.1.2/runtime/). Один координатор, две LLM-роли, локальный PS03. Рекомендуемая граница адаптера: источник -> read-only нормализация с account scope и coverage -> PS01 -> отдельный critical_alert и/или PS02 -> backend checks -> finalize -> approval gate -> локальный реестр -> PS03 scheduler. Внешняя запись отсутствует. Telegram — возможный согласованный пользовательский канал, не подключён в этом выпуске.

| Сервис | Цель будущего адаптера | Ограничение |
|---|---|---|
| Gmail | Чтение входящих, IDs и метаданных | Не отправлять, не менять ярлыки/прочитанность |
| Google Tasks | Снимок задач, дедупликация и предложения | Date-only не превращать в точное время; не создавать/менять без approval |
| Calendar | Снимок интервалов, конфликт, предложение события | Не заявлять доступные слоты без данных; не писать без approval |
| Telegram | Согласованный приватный канал | Реальный транспорт и разрешения требуют проверки |

MCP First при доказанной совместимости/доступности; API fallback только с теми же разрешениями. Никаких предположений о конкретном доступном MCP endpoint, тарифе или OAuth. Preflight будущей интеграции: идентичность аккаунта, минимальные scopes, чтение синтетических/тестовых объектов, freshness, pagination, cursor, coverage, отказ доступа, version conflicts, idempotency, provider reconciliation, quiet policy, проверка доставки; затем отдельное согласование любых мутаций. A01 приоритет 3I+2.5U+2.5R+2B, null при неизвестном взвешенном компоненте; U доверенный, ручной override. A04 scope/evidence; A06 локальное расписание; A07 exact payload approval. Не выдавать прототип за промышленную реализацию.

OpenClaw/VPS: будущий координатор может вызывать PS01/PS02 как read-only workers с BASE и JSON, хранить состояние локально и вызывать Python PS03 вне LLM. Не развёртывать сейчас. Проверенная модель экспериментов GPT-6.2 Sol Medium Standard, не гарантируется доступность любого будущего runtime; Budget First, никакого автоматического перехода на платный API. Ресурсные лимиты подписки не SLA. Реальные учётные данные не включать в Git или prompts.

PAIM источники: [A01/A04/A06/A07](https://github.com/AABrovarnik/PAIM/blob/29785be96a7866b83f7da0bbb685bcbea455b02f/docs/architecture/ALGORITHMS.md), [security snapshot](https://github.com/AABrovarnik/PAIM/blob/39e7a78479268236fa001bd8664ac724b1eec57b/docs/architecture/INTEGRATIONS_SECURITY.md). Исторические ветки не изменять. Этап II Яндекс не начат, любые действия требуют отдельного разрешения.

"""PS03 template registry for Russian presentation."""

VERSION = "0.1.2"

NOTIFICATIONS = {
    "due": "Срок",
    "due_elapsed": "Срок прошёл",
    "check": "Контрольная проверка",
    "await_response": "Проверить, поступил ли ответ",
    "measurement_check": "Проверить показания",
    "status_check": "Проверить статус",
    "payment_check": "Проверить оплату",
    "review": "Обзор",
    "alert": "Критическое оповещение",
}

REASONS = {
    "ready": "Время напоминания наступило.",
    "restricted": "Уведомление недоступно.",
    "uncertain": "Исход доставки неизвестен; требуется проверка.",
    "delivered": "Доставка подтверждена; повтор подавлен.",
    "suppressed": "Повтор подавлен.",
    "freshness_stale": "Данные устарели; требуется проверка.",
    "freshness_unknown": "Свежесть данных не подтверждена; требуется проверка.",
    "eligibility_unknown": "Условия уведомления требуют проверки.",
    "quiet": "Действуют тихие часы.",
    "deferred": "Напоминание отложено по политике.",
    "future": "Время напоминания ещё не наступило.",
}

LIMITATIONS = {
    "coverage_partial": "Охват напоминаний неполный.",
    "coverage_stale": "Данные об охвате напоминаний устарели.",
    "coverage_unavailable": "Охват напоминаний недоступен.",
}

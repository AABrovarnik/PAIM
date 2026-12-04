# Паспорт испытаний AITM v1.0

Доказательства относятся к исходным реализациям, не к повторному прогону в момент упаковки. Все данные синтетические. [v0.1.0](../../reports/CODEX_TEST_REPORT_V0.1.0.md): 9 fresh workers, 7/9 strict PASS, 9/9 schema и semantic. [v0.1.1](../../reports/CODEX_TEST_REPORT_V0.1.1.md): 18 fresh workers, 17/18 PASS после ручного просмотра, N08 FAIL, 24/24 unit, 18/18 structural/semantic. Старые строгие поля 8/9, два legacy projection schema incompatibilities по D06; новая рубрика 9/9 regression не эквивалентна старой. [v0.1.2](../../reports/CODEX_TEST_REPORT_V0.1.2.md): PASS, 24+16=40 unit, 12/12 offline replay сохранённых PS01/02, 6/6 PS03 regression +3/3 new deterministic, 3/3 examples, 206/206 исторических файлов. Не трактовать offline replay как новые независимые LLM ответы; optional selector отсутствует, NOT RUN.

| Дефект | Итог проверенного объёма |
|---|---|
| D01 | Fixed reference scheduler для сохранённых reminders; новые P0 при outage открыты |
| D02 | Fixed scoped action IDs и отдельная финализация |
| D03 | Fixed schema + semantic gate |
| D04 | Fixed проверенный контракт; реальный OAuth NOT RUN |
| D05 | Fixed отдельный critical_alert |
| D06 | Fixed dry-run approval |
| D07 | Fixed empty body review |
| D08 | Fixed conflict/unknown timezone по новой рубрике |
| D09 | Fixed canonical presentation, N08 и G01–G03 PASS |

[Реестр](../../reports/DEFECT_REGISTER_V0.1.2.md), [сравнение 0.1.0/0.1.1](../../reports/REGRESSION_COMPARISON_V0.1.0_V0.1.1.md), [0.1.1/0.1.2](../../reports/REGRESSION_COMPARISON_V0.1.1_V0.1.2.md), [машинные проверки](../../versions/v0.1.2/tests/CHECK_RESULTS.json), [манифест](../../versions/v0.1.2/tests/RUN_MANIFEST.json).

Ресурсы workers: v0.1.0 132549 input +4057 output, 148.642s CLI; v0.1.1 259077 input +5805 output, 238.530s CLI; v0.1.2 zero worker invocations/tokens. Парные шесть PS03: 85170 input +1586 output, 71s CLI в v0.1.1 против 0 worker calls и 0.021099s локального решения/рендеринга в v0.1.2 (разные измеряемые участки); полный offline 2.668s. Дополнительные расходы по отчётам $0, coordinator tokens/time и TCO не измерены, не считать нулевыми. [Ресурсы v0.1.0](../../reports/RESOURCE_USAGE_CODEX.md), [v0.1.1](../../reports/RESOURCE_USAGE_V0.1.1.md), [v0.1.2](../../reports/RESOURCE_USAGE_V0.1.2.md).

Ограничения: малая выборка, не production benchmark, live OAuth/провайдерная запись/доставка/reconciliation/leases/fencing не испытаны. Изоляция чтения host в Codex не доказана полностью. Неподтверждённые свободные тексты PS01/02 остаются риском; D09 закрыт в стандартном PS03, не доказательство отсутствия галлюцинаций всей системы. Итоговая оценка учебного задания за владельцем.

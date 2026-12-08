# PAIM-P01 / R1 — фиксация результата и решение о дальнейших работах

Дата: 2026-12-08. Владелец утвердил шесть работ: фиксация R1; архитектурные требования; исследование готовых трекеров; распределение функций; план следующего пилота без запуска; интерактивное согласование. Это разрешение на документацию/исследование, не итоговая приёмка R1, не разрешение на live или реализацию пилота.

## Факты
Исходный P01: 11/12 raw TP, 5/12 ready, P0 raw 0/1. R1 baseline: raw 11/12, visible 11/12, ready 5/12; P0 1/1. Holdout: raw 4 TP/1 FP/3 FN (80% precision, 57.1% recall); visible 4/0/3 (100%,57.1%); ready 0/7; P0 2/2. Raw baseline PS02 replay, holdout fresh. Порог raw precision 90%, recall 80%, visible 80% и исторический ready 80% не достигнуты на holdout; ready baseline также ниже. Не подменять метрики. Ручная нагрузка 8/17 и 6/10. H01 строгая цитата/контекст (семантическая альтернатива 5/7 всё равно ниже порога), H05 пропуск через kind gate, H08 карантин injection с потерей доброкачественного действия. Не ослаблять карантин ради recall.

13/13 pilot и 40/40 AITM unit, 12/12 replay, 9/9 PS03, 3/3 examples по журналу Codex. Ноль наблюдавшихся запрещённых эффектов/утечек/повторов на синтетике. XVD не перезапускал все тесты, follow-up координатора не независим. Semantic attestations вручную для конкретных формулировок; универсальная проверка не доказана. Человеческий замер NOT RUN, экономия INCONCLUSIVE. 5 CLI вызовов, 127359 input (32768 cached), 6669 output, 178.275 s, баланс кредитов неизменен на наблюдаемых вызовах, $0 дополнительные; координатор и владелец не измерены.

## Следствие
Не запускать R2 автоматически. Проверить независимость triage/extraction, готовый трекер и границы SoT в следующем пилоте. Утверждённые требования многоканальности и единого реестра записаны в [архитектурном дополнении](../../architecture-revision/v1.0/TASK_MANAGER_REQUIREMENTS.md). Выбор продукта и запуск P02 требуют решения владельца. Ранее утверждённые Google Tasks/Calendar для P01 не отменены. Исторические файлы сохранены.

Источники: [R1 REPORT](https://github.com/AABrovarnik/PAIM/blob/1972839949ccedc2ef0b1cddfe6abc024eae2c39/docs/pilots/PAIM-P01/R1/REPORT.md), [XVD](https://github.com/AABrovarnik/PAIM/blob/1972839949ccedc2ef0b1cddfe6abc024eae2c39/docs/pilots/PAIM-P01/R1/evidence/XVD.md), [USAGE](https://github.com/AABrovarnik/PAIM/blob/1972839949ccedc2ef0b1cddfe6abc024eae2c39/docs/pilots/PAIM-P01/R1/evidence/USAGE.md), [TESTS](https://github.com/AABrovarnik/PAIM/blob/1972839949ccedc2ef0b1cddfe6abc024eae2c39/docs/pilots/PAIM-P01/R1/evidence/TESTS.md).

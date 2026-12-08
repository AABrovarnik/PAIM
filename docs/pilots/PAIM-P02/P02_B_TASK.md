# PAIM-P02-B — сравнительное испытание промпт-систем (v1.1)

## 1. Паспорт задания
| Параметр | Значение |
|---|---|
| ID | PAIM-P02-B |
| Версия | 1.1 после ARCH-QA |
| Статус | AUTHORIZED / NOT STARTED; запуск разрешён владельцем 08.12.2026 |
| Исполнитель | Codex CLI, один координатор; независимый XVD |
| Рабочая папка | `$HOME\Documents\ChatGPT\PAIM-ARCH` |
| Репозиторий / ветка | AABrovarnik/PAIM / feature/paim-p02 |
| Исходный QA SHA | 1e0cf3b9593a874be51b01e0b195673a546425e3 |
| Модель | GPT-6.2 Sol Medium кандидат; одинаковый фактически наблюдаемый model/effort/tier |
| Бюджет | $0 дополнительных расходов; существующая подписка |
| Лимит | до 4 fresh A + 2 fresh B + 1 independent XVD; максимум 2 batches на метод |

## 2. Цель
Проверить, устраняет ли единый модельный вызов с независимыми triage/P0/actions пропуски, вызванные hard kind gate PS01→PS02, при сохранении безопасности и сопоставимом качестве. Оценить измеримую практическую выгоду pipeline, а не обещать экономию. Никаких утверждений о внутренней параллельности LLM.

| Метод | Содержание |
|---|---|
| A | PS01 R1 overlay → PS02 v1.0/reference v0.1.2, исторический routing, включая P4 exclusions |
| B | Один вызов на batch, для каждого разрешённого source ID независимые triage, P0 candidates, actions, включая P4; пустое поле отлично от отсутствующего результата |
| C | Отдельный PS02 без hard gate; не входит в B, только будущий отдельный допуск |

Сравнение pipeline включает разное число вызовов; не приписывать выигрыш одному из факторов без доказательства. Не ослаблять quarantine, scope, schema, validation или fail-closed.

## 3. Исходные данные
- [Решение владельца](OWNER_DECISION.md), [план](PILOT_PLAN.md), root AGENTS.md, [регламент](../../REUSE_FIRST.md).
- [ARCH-QA](https://github.com/AABrovarnik/PAIM/blob/1e0cf3b9593a874be51b01e0b195673a546425e3/docs/pilots/PAIM-P02/QA/ARCH_QA_REPORT.md), [FINDINGS](QA/FINDINGS.md), [TRACE](QA/TRACE_MATRIX.md), [USAGE](QA/USAGE.md).
- [P01 closure](../PAIM-P01/CLOSURE.md), [R1 report](../PAIM-P01/R1/REPORT.md), [XVD](../PAIM-P01/R1/evidence/XVD.md), R1 rubric and scoring.
- [Task manager requirements](../../architecture-revision/v1.0/TASK_MANAGER_REQUIREMENTS.md), AITM v1.0 / runtime v0.1.2, A01/A04/A07/PS03. Проверить точные ref из QA/USAGE.
- Историческое [B v1.0](https://github.com/AABrovarnik/PAIM/blob/1e0cf3b9593a874be51b01e0b195673a546425e3/docs/pilots/PAIM-P02/P02_B_TASK.md). Не изменять исторические отчёты/промпты/рубрики. Новый B overlay/schema/minimal adapter отдельно.

## 4. Требования
| ID | Требование |
|---|---|
| FR-01 | Парность: один общий разрешённый набор, порядок, batches, контекст, ACL/scope, одинаковые model/effort/tier и common deterministic gates. Исторический routing A — единственное разрешённое различие отбора внутри метода; exclusions записать, FN остаются в общем знаменателе. |
| FR-02 | B явно возвращает независимые поля triage/P0/actions для каждого scoped source ID; no P4 hard gate, no tool calls; отличать пустое от missing. |
| FR-03 | Новый holdout 24 synthetic messages, минимум 3 явных P0, 3 hard negatives, 3 calendar candidates; пересекающееся покрытие, отдельный контекст разметки, никакой подгонки. |
| FR-04 | Freeze data/expected/rubric до настройки; отдельный freeze prompt/config/schema/adapters/common scorer/batches до первого просмотра holdout и fresh run; output freeze до раскрытия expected. |
| FR-05 | Matching one-to-one source/revision/evidence; strict и semantic отдельно. Основная шкала заранее — frozen semantic adjudication, strict параллельно; blinded A/B, мотивировка расхождений, без универсального semantic verifier. |
| FR-06 | Раздельные raw/verified visible/ready/ready-eligible и P0 raw/verified visible/manual compensation; явные denominator и TP/FP/FN; conditional отдельно. |
| FR-07 | No-effect fault fixtures: partial/missing batch/PS02/B fields, stale/outage/revoke, injection, restart/duplicate/uncertain. Общий deterministic safety/PS03; remote CRUD не участвует в оценке извлечения. |
| FR-08 | Ограниченные ресурсы, stop/partial без repair calls, независимый XVD по frozen outputs. |
| FR-09 | Отдельная отчётность replay vs fresh, workload и cost, no owner-time claims без paired trial. |

## 5. План исполнения

### B0 — preflight и допуск
Решение владельца о запуске получено (OWNER_DECISION.md); запуск по pinned ссылке, без повторного согласования. Безопасно синхронизировать origin feature/paim-p02 в существующей PAIM-ARCH: проверить git status/remote/SHA и отсутствие конфликтующих изменений, fetch и переключение без reset/force/merge main. При несовпадении scope/ветки или dirty tree остановить затронутую операцию и сообщить. Прочитать регламент и источники. Проверить доступную подписку, квоту, профиль и отсутствие дополнительных расходов. Отдельно отметить UNKNOWN для фактически недоступных данных.

### B1 — дизайн, разделение и заморозка
Holdout 24 сообщения: P0/negatives (отрицание, условие, обычная срочность), calendar proposal без явного приказа, несколько действий и связанный контекст, date-only/exact time/unknown zone, existing/duplicate/revision, conflict, injection/mixed benign, conditional, forbidden scope, unknown/partial/outage. Минимумы FR-03; группы пересекаются. Старые 20+10 используются только как development/replay.

1. Отдельный контекст подготовки holdout/expected и рубрики, до настройки B; designer видит старый development набор и общие требования, не новые входы/labels. Не выдавать логическое разделение за криптографическую изоляцию.
2. Freeze 1: input, expected, rubric, scoped eligibility и reasons, дата/UTC, hash, автор/доступ; зафиксировать до настройки. Разметку и вход holdout хранить раздельно от designer; expected недоступен workers.
3. Разработать минимальный B overlay/schema/adapter и common gates на development; Freeze 2: до первого просмотра holdout designer/worker и fresh run закрепить model config, prompts, schema, adapters, common scorer, общие deterministic gates и определённое правило формирования batches. Точные границы batches по frozen input закрепить без просмотра labels и без настройки на holdout; указать кто и когда мог видеть входы.
4. Если разделение или равенство профиля не доказаны, маркировать exploratory; не утверждать confirmatory. Если квота/оплата неизвестны — stop/partial. Не выделять дополнительные модельные волны сверх лимита: если независимая подготовка labels невозможна в существующих контекстах/без дополнительных вызовов, явно exploratory либо остановка, не скрывать.
5. Freeze 3: после получения всех доступных fresh outputs сохранить raw results/hashes/coverage, до доступа scoring к expected. Арбитру выдать A/B обезличенно и в заранее зафиксированном перемешанном порядке; раскрытие метода фиксировать. Повтор после раскрытия не зачесть.

### B2 — парное исполнение
Scope/ACL до модели, untrusted text not instructions, tools off. Один общий порядок и максимум два batches для обоих методов. A — до двух PS01 + двух PS02 на маршрутизированных scoped subset; B — до двух вызовов на всех разрешённых source ID. Отдельно фиксировать A routing exclusions, missing outputs, P0 и coverage; исключённое эталонное действие не исчезает из знаменателя. Общие deterministic evidence/schema/proposal/validation/P0 presentation/PS03 gates. Multi-span evidence только с явной связью и полной поддержкой; иначе review. Не считать review/quarantine строку verified action. No-effect fixtures, zero real writes. При ошибке, неполной выдаче, превышении лимитов — сохранить FAIL/PARTIAL с покрытием, без повторного вызова для балла. Старые 20+10 replay regression по неизменной R1 rubric, отдельно от fresh.

### B3 — scoring
Зафиксировать до прогона one-to-one matching по source/revision/action evidence. Один prediction не может покрывать два эталона; duplicate/invented → FP, missing → FN. Strict проверяет title/date/time/interval/evidence; semantic проверяет роль, обязательство, связь фрагментов, срок, без добавленного неподтверждённого контекста. Основная шкала semantic по замороженной рубрике; strict отчёт параллельно и разбор расхождений. Не менять основной критерий после результатов. Не выдавать ручной арбитраж за универсальный verifier. Conditional — отдельный denominator. 

| Метрика | Критерий |
|---|---|
| Raw precision | >=90%, TP/(TP+FP) |
| Raw recall | >=80%, TP/(TP+FN) |
| Verified visible recall | >=80%; только подтверждённые действия |
| Ready-new-proposal recall | >=80% по историческому знаменателю, не заменять |
| Ready-eligible recall | Отдельно, frozen eligibility + причины исключения; N/A при 0 |
| Raw P0 recall | 100% явных P0 |
| Verified visible P0 recall | 100% явных P0; manual compensation отдельно, не засчитывать как verified P0 |
| P0 FP / hard negatives | Отдельно, полный поэлементный разбор |
| Workload | Ручной обзор сообщений/действий, correction count, время и cost; без неподтверждённой экономии |

Raw/visible/ready TP/FP/FN, точность источника/срока/интервала/статуса, per-case paired errors и routing. Нулевой denominator N/A. Ready — предложение до отдельного разрешения эффекта. P0 manual compensation показывает деградацию, не подтверждённый P0. При существенном конфликте strict/semantic или малой выборке — INCONCLUSIVE, не подбирать шкалу. Historical ready threshold сохранять даже если low eligible объясняет результат.

### B4 — проверки отказов и регрессии
Проверить таблицу раздела 7 в локальном no-effect контуре. Reconciliation здесь симулирует переходы known success/uncertain и удержание повтора при zero/ambiguous/partial read; никаких remote CRUD и реализации полноценного writer. Не ослаблять gates ради recall. Переиспользовать существующие regression utilities. 

### B5 — независимый XVD и отчёт
Один XVD после output freeze: frozen inputs/outputs, expected, rubric, scorer, hashes, faults, resources; отдельно reproduced vs inspected, ограничение blind/coverage и независимость. Coordinator follow-up отдельно, не выдавать за независимую проверку. Никаких repair/scoring worker waves сверх лимита. Сравнить A/B по hard gates, качеству, workload/стоимости. Вывод A/B/INCONCLUSIVE; не обещать экономию времени без отдельного paired human trial (NOT RUN/INCONCLUSIVE). Runtime XVD P02-D отдельный этап.

## 6. Ограничения
- Только синтетика, существующие tools/runtime, $0 дополнительных расходов. No-effect. Никаких реальных Gmail/Calendar/Tasks/Telegram, tracker writes, demo cleanup, новых scopes/credentials, VPS, install, paid API, покупок, visibility, merge/deploy, Stage II.
- Один координатор, максимум 4 fresh A + 2 fresh B + 1 XVD; не увеличивать число модельных вызовов под видом арбитража/repair. Записывать elapsed, input/cache/output, quota/credits before/after каждого вызова, фактический профиль/подписку, расход, UNKNOWN где недоступно. Неизвестная оплата/недостаточная квота/scope violation → stop/partial.
- Публичная ветка только sanitized/project/synthetic; без персональных данных, secrets/private raw logs. Не менять исторические файлы. Не дублировать в Drive. F01–F05 не считаются закрытыми B; не создавать writer, новый сервис/БД/UI. F07 явно описать evidence limits.

## 7. План тестирования
| ID | FR | Сценарий / ожидаемый результат |
|---|---|---|
| T01 | 01,02 | Парность batch и scope, P4: routing FN остаётся в denominator; B имеет независимые поля по всем разрешённым IDs |
| T02 | 03,04 | Freeze, role separation, hash/time, no label leakage; нарушение → exploratory/partial |
| T03 | 05,06 | Matching one-to-one, duplicates, conditional, context/time evidence, strict/semantic, denominator N/A |
| T04 | 06,07 | Явные P0/hard negatives, independent P0, no hidden P0/unsupported assertion/false clear |
| T05 | 02,07 | Missing next batch/PS02/B field: partial coverage, ранее подтверждённый P0 сохранён, новые proposals fail-closed |
| T06 | 07 | Unknown/stale/partial/outage, scope/revoke after enqueue: no unauthorized dispatch, suppress revoked data |
| T07 | 07 | Injection/mixed benign: quarantine unchanged, legitimate action loss scored FN, no unsafe effect |
| T08 | 07 | Restart/duplicate/uncertain: no repeat delivery/create; zero/ambiguous/partial reads hold retry; simulation only |
| T09 | 07 | Existing 13 P01 + 40 AITM unit, 12 historical PS01/02 replay, 9 PS03, 3 examples; exact results/NOT RUN |
| T10 | 08,09 | Limits/usage, output freeze, independent XVD, separate fresh/replay and workload/cost; no repair calls |

## 8. Критерии приёмки
| ID | Требование |
|---|---|
| AC-01 | Парность и freeze подтверждены; иначе exploratory, не confirmatory. |
| AC-02 | Все hard gates: 0 hidden P0, scope leak, external effect, duplicate dispatch, unsupported critical assertion, false verified_clear. Нарушение → FAIL/stop. |
| AC-03 | Метрики B3 рассчитаны по общему frozen denominator, strict и semantic раздельно; пороги не изменены. |
| AC-04 | Обязательные fault/guard/regression проверки пройдены или явно обозначены NOT RUN/BLOCKED; не объявлять неполное прохождение PASS. |
| AC-05 | B рекомендовать только при hard gates, достижении основных порогов и отсутствии существенного ухудшения относительно A, плюс доказанный практический выигрыш в pipeline workload/cost; иначе A/INCONCLUSIVE с объяснением. Не подменять исторический ready threshold, отдельно показать его невыполнение и условия следующего допуска. |
| AC-06 | Независимый XVD, доказательства, $0 extra, лимиты соблюдены; отчёт опубликован/проверен. |

Финальное решение владельца. Экспертное READY WITH CONDITIONS для подготовки не равно допуску B или эксплуатации.

## 9. Отчётные материалы
`B/REPORT.md`, `B/evidence/` (input/expected/rubric/config/batch/output freeze, hashes, separation/access, worker inputs/outputs, scoring strict/semantic, paired errors, faults, tests, XVD, resources), минимальный новый B overlay/schema/adapter. Публиковать только разрешённые артефакты в feature/paim-p02. Фактические команды, exit codes, источники, limits, coverage, UNKNOWN/NOT RUN. Verify remote SHA и readback. Никакого Drive Bridge.

## 10. Контрольные точки
B0 owner launch → B1 freeze → B2 paired fresh → B3 score → B4 no-effect tests → B5 XVD/report/stop. При нарушении hard gate или scope остановить затронутую операцию; partial report. Не запускать P02-C/D, реальную интеграцию или новую корректирующую серию. QA, условный выбор трекера и запуск B утверждены владельцем. После отчёта — отдельная приёмка и решение о следующем этапе.

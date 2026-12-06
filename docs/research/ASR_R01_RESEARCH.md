# ASR-R01 — готовые решения для артефактов и Skills

Дата исходного исследования: 2026-12-06. Статус: предварительный исследовательский срез, не решение о внедрении. Настоящий файл консолидирует результаты предыдущего обсуждения, без нового аудита внешних репозиториев или практических испытаний. Методология: [Reuse First](../REUSE_FIRST.md).

## 1. Резюме

Собственный ASR (Artifact & Skill Registry) пока не нужен как приложение: достаточно Markdown-каталога. Использовать стандарт Agent Skills, готовые генераторы и установщики, офисные библиотеки и инструменты тестирования. Сохранить собственную логику PIB, MEC, AITM и XVD там, где она действительно добавляет ценность. Проверять лицензии конкретных файлов и зависимости по фиксированному commit до заимствования; публичный код не обязательно свободен для распространения.

## 2. Аналоги методологии

[ELAP Reuse before buy before build](https://elap-aa3ebc.pages.code.europa.eu/principles/reuse-before-buy-before-build.html), [UK Technology Code of Practice](https://www.gov.uk/guidance/the-technology-code-of-practice), [NHS reuse before buy/build](https://digital.nhs.uk/developer/architecture/principles/reuse-before-buy-build), [GOV.UK Share and reuse technology](https://www.gov.uk/guidance/share-and-reuse-technology). Не писать собственный DRG-фреймворк. Использовать короткий регламент и соразмерный задаче анализ.

## 3. Skills: кандидаты и конкретные файлы

Ссылки на upstream main являются навигационными, не замороженными доказательствами версий. Перечень основан на предыдущем обзоре; наличие каждого указанного файла, лицензия и исполнение не перепроверены в этой итерации.

| Кандидат / источник | Файлы и функции для повторного использования | Решение |
|---|---|---|
| [Anthropic Skills](https://github.com/anthropics/skills) | skills/skill-creator/SKILL.md; references/schemas.md; scripts/run_eval.py; agents/grader.md; agents/analyzer.md; eval-viewer/generate_review.py; scripts/aggregate_benchmark.py | Адаптировать методику, тесты и отчётность |
| [Claude official plugin](https://github.com/anthropics/claude-plugins-official/blob/main/plugins/skill-creator/skills/skill-creator/scripts/run_loop.py) | run_loop.py: итерации, train/test, параллельность, отчёты | Сократить ресурсы; отделить финальный holdout от набора выбора версии |
| [OpenAI Skills](https://github.com/openai/skills) | skills/.system/skill-creator/SKILL.md, scripts/init_skill.py, scripts/generate_openai_yaml.py, skill-installer, install-skill-from-github.py | Приоритетный кандидат для Codex; не писать повторно scaffolding |
| [Vercel Skills](https://github.com/vercel-labs/skills) | README.md, package.json, docs/agents.md; CLI установки и управления | Проверить переносимость и каталоги в изолированной папке |
| [ClawHub](https://clawhub.ai) | Каталог OpenClaw Skills | Не устанавливать непроверенные пакеты |
| [Agent Skills Specification](https://agentskills.io/specification) | SKILL.md, scripts/, references/, assets/ | Использовать стандарт; tests/examples/schemas опциональны |
| [OpenAI Skill Evals](https://developers.openai.com/blog/eval-skills) | Методика тестирования | Сопоставить с XVD |

Лицензии: проверить LICENSE каждого Skill, в особенности Anthropic Document Skills (не переносить автоматически лицензию корня на все каталоги), OpenAI, Vercel и ClawHub-пакеты. Проверить исходный код install scripts, сетевые действия, доступ к файлам и секретам, lockfiles, разрешения, происхождение зависимостей. Не запускать npx или установщики без согласования.

## 4. Артефакты и знания

- [Anthropic Document Skills](https://github.com/anthropics/skills/tree/main/skills): docx, xlsx, pdf, pptx — готовые инструкции и вспомогательные scripts; проверить индивидуальные лицензии.
- [appautomaton/document-SKILLs](https://github.com/appautomaton/document-SKILLs): альтернативные Document Skills и тесты с uv; предварительно MIT в корне, права на производные Anthropic материалы требуют проверки.
- [Open Artifact](https://github.com/JimLiu/open-artifact): artifact-types/docs/SKILL.md, skills/open-artifact/, plugins/, структурированное представление документов и локальный daemon — кандидат для сложных сценариев. Предварительно Apache-2.0; проверить конкретную версию и пути. Отложить для простых отчётов.
- [MarkItDown](https://github.com/microsoft/markitdown): преобразование документов в Markdown; использовать локальный режим при необходимости.
- [Docling](https://github.com/docling-project/docling): сложные PDF, таблицы, JSON/Markdown; проверить CPU/RAM и зависимости, применять если базового импорта недостаточно.

### Библиотеки

Лицензии ниже — справочные ориентиры предыдущего обзора, не заключение лицензионного аудита.

| Инструмент | Назначение | Предварительная лицензия |
|---|---|---|
| [Pandoc](https://github.com/jgm/pandoc) | MD → DOCX/HTML/PDF (PDF может требовать отдельный движок) | GPL-2.0-or-later |
| [Jinja2](https://github.com/pallets/jinja) | Шаблоны | BSD-3-Clause |
| [python-docx](https://github.com/python-openxml/python-docx) | DOCX | MIT |
| [docxtpl](https://github.com/elapouya/python-docx-template) | DOCX по шаблону | LGPL-2.1 (уточнить версию) |
| [openpyxl](https://openpyxl.readthedocs.io/) | XLSX, не вычисляет формулы самостоятельно | MIT |
| [XlsxWriter](https://github.com/jmcnamara/XlsxWriter) | Генерация XLSX | BSD-2-Clause |
| [PptxGenJS](https://github.com/gitbrent/PptxGenJS) | PPTX | MIT |
| [pypdf](https://github.com/py-pdf/pypdf) | PDF | BSD-3-Clause |
| [ReportLab](https://www.reportlab.com/) | PDF generation | BSD |
| [Mermaid](https://github.com/mermaid-js/mermaid) | Схемы | MIT |

Минимальный набор выбирается по задаче: Markdown + при необходимости Jinja2/Pandoc; XLSX — openpyxl; PDF — подходящий готовый renderer. Не устанавливать всё сразу.

## 5. QA и воспроизводимость

JSON Schema/Pydantic для структуры; pytest/unittest для детерминированных тестов; python-docx/pypdf/Poppler для проверки файлов; Playwright для UI/визуальных регрессий; uv/lockfiles для зависимостей; Git для доказательств. [Promptfoo](https://github.com/promptfoo/promptfoo) — кандидат для evals и adversarial checks, не гарантирует бесплатное исполнение моделей. Проверять содержательную правильность и визуальное качество отдельно от успешного открытия файла; для Excel проверять результаты расчётов независимым механизмом.

## 6. Совместимость с рабочей средой

Windows/VS Code/Codex CLI и Ubuntu VPS с Python/Node — известные ранее рабочие среды; текущие версии и ресурсы не измерялись. Python-библиотеки и Pandoc — вероятно доступны на обеих платформах; Node/npm нужен Vercel Skills и PptxGenJS; Claude Skill Creator может зависеть от Claude CLI и его режима авторизации; OpenAI Skill Creator ориентирован на Codex. Docling/Open Artifact требуют отдельной проверки RAM, CPU, daemon и зависимостей. Стандарт SKILL.md не гарантирует одинаковые пути установки, tools и поведение Codex/Claude Code/OpenClaw.

Начать на Windows в изолированной папке. VPS и существующие службы не трогать. До запуска проверить версии CLI, Python/Node, лицензии, quota, зависимости и отсутствие обращения к платному API.

## 7. Build vs Reuse для собственных проектов

| Проект | Сохранить | Переиспользовать / пересмотреть |
|---|---|---|
| PIB | Методика построения проектных инструкций | OpenAI/Anthropic Skill Creator для структуры, упаковки, валидации; не дублировать генераторы |
| MEC | Требования к контексту, доказательствам и межагентному обмену | Сначала сопоставить с нативными механизмами Codex/Claude/OpenClaw; не продолжать универсальную платформу без gap analysis |
| AITM | PS01/02 и детерминированный PS03, проверенный runtime | Проверить упаковку в Agent Skills без изменения поведения, переиспользовать installer |
| XVD | Независимость экспертизы, frozen inputs, evidence, ресурсные ограничения | Skill Creator evals, pytest, Promptfoo; не строить новый универсальный evaluator |
| Artifacts | Критерии качества, независимая проверка | Document Skills и офисные библиотеки вместо собственных форматов |
| Skills | Политика допуска, версия, происхождение | Vercel Skills / OpenAI Installer вместо собственного installer |
| Knowledge | Provenance, актуальность, ACL, lifecycle | MarkItDown / Docling вместо новых парсеров |

Актуальные исходники PIB/MEC в первоначальном исследовании не были повторно проверены; рекомендации условные. AITM baseline: [v1.0](https://github.com/AABrovarnik/PAIM/tree/68c0b8f633df542a7f8601d2519dfaf597b4a435/docs/aitm/releases/v1.0). XVD: [эксперимент 002](https://github.com/AABrovarnik/PAIM/tree/29785be96a7866b83f7da0bbb685bcbea455b02f/docs/experiments/xvd-exp-002). Не изменять исторические доказательства.

## 8. Минимальная программа экспериментов (NOT RUN)

| Этап | Действия после разрешения | Критерий |
|---|---|---|
| ASR-EXP01 | Один небольшой отчёт MD/DOCX/PDF готовыми средствами | Содержание, таблицы, читаемость, открытие, время, воспроизводимость |
| ASR-EXP02 | Один официальный небольшой Skill в Codex, затем в Claude Code/OpenClaw | Структура, активация, одинаковый результат, отсутствие лишних полномочий |
| ASR-EXP03 | Независимая проверка результатов EXP01/02 существующими инструментами и XVD | Сохранённые входы, outputs, команды, evidence, расход ресурсов |

Критерии оценки: функциональность 30%, простота 20%, воспроизводимость 15%, совместимость 15%, безопасность/лицензия 10%, ресурсы 10%. Обязательная безопасность и лицензия — hard gate независимо от балла. Не выставлять экспериментальные баллы до выполнения. Перед опытом зафиксировать commit, license, зависимости, вход, ожидаемый результат, лимит и разрешение. Дополнительный бюджет по умолчанию $0.

## 9. Решение и ограничения

Приоритет: Agent Skills spec → OpenAI Skill Creator → Document Skills и Pandoc/стандартные библиотеки → Vercel CLI → Anthropic evals → XVD. Open Artifact и сложный RAG отложить. Не разрабатывать ASR-приложение, новый формат, installer, office engines, DRG-фреймворк или универсальный тестовый движок без доказанной необходимости.

Исследование предварительное: не завершены построчный аудит, проверка всех LICENSE по зафиксированным версиям, dependency/security review и практические smoke-tests. Никаких новых установок, экспериментов, платных операций, изменений PIB/MEC/AITM/XVD или этапа II не разрешено этим документом. 

# Целевая архитектура

PAIM Architecture Revision Pack v1.0 · 2026-12-05 · DRAFT / FOR INDEPENDENT REVIEW. Разрешена подготовка документации; реализация, live access, merge, deployment и этап II не разрешены. Решения — предложения, если не указано иное.

Предложение: модульный монолит, интерфейсы заменяемы. Один логический coordinator, не обязательно один процесс; общий Core не зависит от LLM или OpenClaw. Разработка и эксплуатация разделены. 
```mermaid
flowchart TD
 U[Owner / Telegram / Web] --> C[Coordinator]
 C --> P[Policy and scope]
 P --> A[AITM / other Skills]
 P --> K[Memory and Knowledge service]
 A --> V[Evidence and validation]
 V --> G[Approval and domain Core]
 G --> D[(Private state)]
 G --> J[Scheduler / outbox]
 P --> I[Integration Gateway]
 I --> S[Provider SoT]
 J --> I
 K --> D
 K --> F[Approved originals / derived index]
 G --> C
```
Основной путь чтения: intent → scope → provider snapshot → normalize → PS01/PS02 (только при необходимости) → validate → proposals/review → local state → PS03. Critical alert независимо от PS02. Внешняя запись в будущем только через approval + gateway; не разрешена сейчас. Memory/KM возвращают ограниченный контекст, не собственные разрешения.
Вариант A (предпочтительный для проверки): OpenClaw orchestration + thin PAIM Core. Вариант B: готовая платформа при прохождении scope/export/observability. Вариант C: собственный тонкий coordinator, если A/B не проходят T00. Никакой конкретный runtime не выбран окончательно. Python reference reuse после contract tests; PostgreSQL кандидат для приватного состояния, SQLite для локального harness. Один scheduler authority; не дублировать cron/OpenClaw jobs и Core dispatch. Production jobs leases/fencing, ownership, observability, backups, purge — требования, не реализованные функции. 

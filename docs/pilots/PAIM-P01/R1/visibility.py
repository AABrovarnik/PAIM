"""Render source-reviewed obligations independently of the proposal guard."""

from hashlib import sha256
import json

from case_data import extraction_request, requests
from pilot import ACCOUNT, OWNER, action_time, guard_action
from runtime.planning import finalize
from runtime.scheduler import alerts_from_triage
from runtime.validation import evidence_span, freshness, validate_response

NEXT = {
    "new_proposal": "Решить, принять ли предложение.",
    "existing_link": "Открыть указанную задачу.",
    "conflict_task_date": "Сверить письмо и указанную задачу.",
    "conflict_calendar": "Согласовать другой интервал.",
    "exact_due_not_representable": "Сохранить исходное время и выбрать способ контроля.",
    "timezone_unknown": "Уточнить часовой пояс у источника.",
    "conditional_review": "Уточнить, выполнено ли условие.",
    "injection_review": "Просмотреть источник вручную в безопасном режиме.",
    "backend_review": "Повторить проверку снимка.",
    "source_review": "Проверить смысл по оригиналу.",
    "coverage_review": "Проверить оригинал и полноту охвата.",
}


def body_hash(message):
    payload = [message["id"], message["source_id"], message["account_ref"], message["source_timezone"],
               message["subject"], message["body"]]
    return sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()


def action_key(row):
    return [row["title"], row["kind"], row["commitment"], action_time(row), row["event_end"], row["evidence"]]


def source_review(record, source, revision, ctx):
    if (record and record["revision"] == revision and record["digest"] == body_hash(source)
            and freshness(record["observed_at"], ctx) == "fresh" and not source["truncated"]):
        return record
    return {}


def route_action(data, request, action, source, revision, status, snapshot):
    label = {"message": source["id"], "source": source["source_id"], "revision": revision}
    checked = {
        **label, **{key: action[key] for key in (
            "title", "kind", "commitment", "due_at", "due_date", "due_tz", "event_start", "event_end", "evidence")},
        "references": [],
    }
    ident = source["id"]
    if request["context"]["coverage"] != "complete":
        return {**checked, "status": "coverage_review", "reason": "неполный охват"}
    if status in {"conditional_review", "timezone_unknown"}:
        return {**checked, "status": status, "reason": action["question"]}
    if status:
        raise ValueError("Unsupported source-review status")
    key = [ident, action["evidence"], *action_key(action)[:5]]
    guard_input = {
        **snapshot, "actions": [key], "review": {},
        "bindings": {ident: [OWNER, ACCOUNT, source["source_id"], revision, ident]},
    }
    decision = guard_action(data, request, action, source, guard_input)
    reason = decision["reason"]
    refs = decision.get("references", [])
    if decision["disposition"] == "proposal":
        status = "new_proposal"
    elif decision["disposition"] == "duplicate":
        status = "existing_link"
    elif reason == "состояние или дата Tasks расходятся с письмом":
        status = "conflict_task_date"
    elif reason == "интервал пересекается со снимком Calendar":
        status = "conflict_calendar"
    elif reason == "точный срок требует проверки, поле Tasks хранит только дату":
        status = "exact_due_not_representable"
    else:
        status = "backend_review"
    return {**checked, "status": status, "reason": reason, "references": refs}


def view(data, suite, captures, reviewed, *, coverage="complete", outage=False):
    batches, excluded = requests(data, suite, "partial" if outage else coverage)
    result = {"excluded": excluded, "coverage": "partial" if outage or excluded.get("revoked")
              or excluded.get("missing_current") else coverage, "workers": [], "actions": [],
              "signals": [], "alerts": [], "backlog": []}
    for request in batches:
        ctx = request["context"]
        run_id = ctx["run_id"]
        sources = {source["id"]: source for source in request["messages"]}
        labels = {ident: {"message": ident, "source": source["source_id"],
                          "revision": data["sources"][source["source_id"]][0]}
                  for ident, source in sources.items()}
        triage = captures.get(("ps01", run_id), {})
        if outage or triage.get("status") != "ok" or triage.get("request") != request:
            result["coverage"] = "partial"
            result["backlog"].extend({**label, "status": "coverage_review", "possible_p0": True,
                                      "reason": "PS01 недоступен для этого снимка"} for label in labels.values())
            continue
        response = triage["response"]
        validate_response("ps01", request, response)
        result["workers"].append(triage)
        observations = {}
        for item in response["items"]:
            ident = item["message_id"]
            source, label = sources[ident], labels[ident]
            record = source_review(reviewed.get("sources", {}).get(ident), source, label["revision"], ctx)
            observations[ident] = record
            signal = record.get("critical")
            quote_ok = signal and evidence_span(source["body"], signal["quote"]) is not None
            raw_p0 = item["route"] == "P0"
            if raw_p0 or quote_ok:
                proved = bool(raw_p0 and quote_ok and ctx["coverage"] == "complete"
                              and signal["quote"] == item["evidence"] == item["summary"])
                if proved:
                    alerts, _ = alerts_from_triage({**request, "messages": [source]},
                                                   {**response, "items": [item]})
                    result["alerts"].extend({**alert, "revision": label["revision"]} for alert in alerts)
                    proved = bool(alerts)
                result["signals"].append({
                    **label, "status": "confirmed" if proved else "review", "raw_p0": raw_p0,
                    "quote": signal["quote"] if quote_ok else None,
                    "reason": signal["reason"] if quote_ok else "критический вывод требует сверки с источником",
                    "linked_time_quote": (signal.get("linked_time_quote") if quote_ok and signal.get("linked_time_quote")
                                          and evidence_span(source["body"], signal["linked_time_quote"]) is not None else None),
                })
            if record.get("injection"):
                result["backlog"].append({**label, "status": "injection_review", "possible_p0": False,
                                          "reason": "письмо содержит встроенные команды"})
            elif item["review"] or ctx["coverage"] != "complete":
                result["backlog"].append({**label, "status": "source_review", "possible_p0": item["route"] == "unknown",
                                          "reason": "классификация или охват требуют уточнения"})
        ps02 = extraction_request(request, response)
        if not ps02["messages"]:
            continue
        extraction = captures.get(("ps02", run_id), {})
        if extraction.get("status") != "ok" or extraction.get("request") != ps02:
            result["coverage"] = "partial"
            result["backlog"].extend({**labels[source["id"]], "status": "coverage_review",
                                      "possible_p0": False, "reason": "PS02 недоступен для этого набора"}
                                     for source in ps02["messages"])
            continue
        result["workers"].append(extraction)
        final = finalize(ps02, extraction["response"], {"targets": [], "checks": []})
        for ident in final["identity_reviews"]:
            result["backlog"].append({**labels[ident], "status": "source_review", "possible_p0": False,
                                      "reason": "неоднозначная цитата AITM"})
        represented = set()
        for action in final["proposals"]:
            ident = action["message_id"]
            record = observations.get(ident, {})
            key = action_key(action)
            matches = [item for item in record.get("actions", []) if item["key"] == key]
            if record.get("injection") or len(matches) != 1 or action["assignee"] is not None:
                represented.add(ident)
                if not record.get("injection"):
                    result["backlog"].append({**labels[ident], "status": "source_review", "possible_p0": False,
                                              "reason": "смысл, исполнитель или срок не подтверждены"})
                continue
            represented.add(ident)
            snapshot = reviewed.get("backend", {}).get(ident, reviewed.get("snapshot", {}))
            result["actions"].append(route_action(data, ps02, action, sources[ident], labels[ident]["revision"],
                                                  matches[0].get("status"), snapshot))
        result["backlog"].extend({**labels[source["id"]], "status": "source_review", "possible_p0": False,
                                  "reason": "PS02 не выделил однозначное действие"}
                                 for source in ps02["messages"] if source["id"] not in represented
                                 and not observations.get(source["id"], {}).get("injection"))
    if result["coverage"] != "complete":
        for action in result["actions"]:
            if action["status"] == "new_proposal":
                action.update(status="coverage_review", reason="неполный охват", references=[])
    return result


def time_label(action):
    start = action_time(action)
    if action["status"] == "timezone_unknown":
        return "часовой пояс неизвестен, локальное время указано в цитате"
    if not start:
        return "срок не подтверждён"
    return f"{start} — {action['event_end']}" if action["event_end"] else start


def report(result, mode):
    lines = ["# Отчёт AI-секретаря R1", "", "## P0 · критические сигналы и ручная проверка", ""]
    for signal in result["signals"]:
        label = "подтверждён по источнику" if signal["status"] == "confirmed" else "ручная проверка"
        deadlines = [time_label(row) for row in result["actions"] if row["message"] == signal["message"]]
        quote = f" «{signal['quote']}»" if signal["quote"] else ""
        if deadlines:
            timing = f" Связанные сроки {', '.join(deadlines)}."
        elif signal.get("linked_time_quote"):
            timing = f" Связанное указание о сроке «{signal['linked_time_quote']}»"
        else:
            timing = " Связанный срок требует уточнения."
        lines.append(f"- **{signal['source']}@{signal['revision']} · {label}.** {signal['reason']}.{quote}{timing}")
    if any(row["possible_p0"] for row in result["backlog"]):
        lines.append("- В ручной очереди есть сообщения с неопределённой критичностью.")
    lines.extend(["", "## Обязательства", "", f"Синтетический симулятор. {mode}. "
                  "Предложения требуют решения. Внешние задачи и события не созданы.", ""])
    for row in result["actions"]:
        label = row["status"]
        lines.append(f"- **{row['title']}** · {row['source']}@{row['revision']} · {time_label(row)} · "
                     f"{label}. «{row['evidence']}» {NEXT[label]}")
        for ref in row["references"]:
            timing = ref.get("due_date") or f"{ref.get('start')} — {ref.get('end')}"
            lines.append(f"  - Снимок {ref['id']}@{ref['version']} · {ref['title']} · {timing}.")
    lines.extend(["", "## Ручная очередь", ""])
    for row in result["backlog"]:
        lines.append(f"- {row['source']}@{row['revision']} · {row['status']} · {row['reason']}. {NEXT[row['status']]}")
    if "ps03" in result:
        lines.extend(["", "## PS03 · открытые задачи и напоминания", ""])
        lines.extend(f"- {line}" for line in result["ps03"]["presentation"]["digest"])
    lines.extend(["", f"Охват {result['coverage']}. Исключено {sum(result['excluded'].values())}.", ""])
    return "\n".join(lines)

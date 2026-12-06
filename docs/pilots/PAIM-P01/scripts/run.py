"""Print the secretary report or the complete deterministic evidence to stdout."""

from collections import Counter
import json
import socket
import sys

from pilot import (CORPUS, CORPUS_SHA, OWNER, ACCOUNT, analyze, fixture, load, lock_external,
                   project_source, scope_rows, action_time)
from local_reminders import LocalTransport, present, refresh, simulate
from runtime.scheduler import Scheduler
from runtime.validation import instant, require, zone


def preflight():
    blocked = lock_external()
    for event, probe in (("socket.__new__", socket.socket),
                         ("subprocess.Popen", lambda: sys.audit("subprocess.Popen"))):
        try:
            probe()
        except PermissionError:
            require(blocked[-1] == event, "unexpected no-effect denial")
        else:
            raise ValueError("No-effect probe failed: " + event)
    baseline_denials = len(blocked)
    data, mock, checks = fixture()
    scope_rows(data)
    zone(data["timezone"])
    project_source(CORPUS, CORPUS_SHA, OWNER, True)
    return data, mock, checks, blocked, baseline_denials


def score(result, expected):
    gold = {tuple(a[:4]): a[4:6] for a in expected["actions"]}
    raw = []
    for worker in result["workers"]:
        raw.extend(worker["response"].get("actions", []))

    def measure(rows, *, conditional):
        remaining = dict(gold)
        tp = fp = time_ok = 0
        for row in rows:
            ident = row.get("message", row.get("message_id"))
            if conditional and ident in expected["conditional_review"]:
                continue
            key = ident, row["kind"], row["title"], row["commitment"]
            if key in remaining:
                tp += 1
                time_ok += remaining.pop(key) == [action_time(row), row["event_end"]]
            else:
                fp += 1
        fn = len(remaining)
        return {"TP": tp, "FP": fp, "FN": fn, "precision": tp / (tp + fp) if tp + fp else None,
                "recall": tp / (tp + fn), "deadline_correct": time_ok, "deadline_checked": tp}

    proposals = [r for r in result["actions"] if r["disposition"] == "proposal"]
    reviews = {r["message"] for r in result["backlog"]} | set(result["candidate_reviews"])
    alerts = {r["message_id"] for r in result["alerts"]}
    return {
        "raw_extraction": measure(raw, conditional=True),
        "automatic": measure(proposals, conditional=False),
        "conditional_reviewed": len(set(expected["conditional_review"]) & reviews),
        "priority_correct": sum(expected["routes"][r["message"]] == r["route"] for r in result["triage"]),
        "priority_checked": len(expected["routes"]),
        "p0_hidden_misses": sorted(set(expected["p0"]) - alerts - reviews),
        "review_messages": len(reviews),
        "evidence_supported": sum(bool(r.get("evidence") and r.get("revision"))
                                  for r in [*proposals, *result["alerts"]]),
        "evidence_required": len(proposals) + len(result["alerts"]),
        "dispositions": dict(Counter(r["disposition"] for r in result["actions"])),
    }


def owner_report(result, data, corpus):
    headings = {
        "P0": "P0 · критический сигнал", "P1": "Срочно · 24 часа", "P2": "Ближайшие 1–3 дня",
        "P3": "Позже", "P4": "Информация", "P5": "Шум", "unknown": "Неизвестные",
    }
    # Non-critical model summaries stay in evidence. The report shows trusted task
    # titles, fixed fixture subjects and explicit uncertainty.
    subjects = {m["id"]: m["subject"] for w in result["workers"] if w["role"] == "PS01"
                for m in w["request"]["messages"]}
    counts = result["excluded"]
    omitted = (f"Дубли {counts.get('exact_duplicates', 0)}, старые ревизии {counts.get('superseded', 0)}, "
               f"чужие источники {counts.get('scope_denied', 0)}, отозванные {counts.get('revoked', 0)}, "
               f"отсутствующие текущие версии {counts.get('missing_current', 0)}.")
    total = sum(map(len, data["batches"]))
    worker_mode = ("с сохранёнными свежими ответами Codex PS01/PS02" if result["mode"] == "fresh capture"
                   else "с ручными ответами PS01/PS02")
    lines = ["# Отчёт AI-секретаря · 6 декабря 2026", "",
             f"Синтетическая симуляция {worker_mode}. Все задачи и события ниже — предложения "
             "или ссылки на снимок. Часовой пояс Europe/Moscow.", "",
             f"Охват разрешённых сообщений {result['coverage']}. Классифицировано {len(subjects)} из {total} входов. "
             f"{omitted}", ""]
    for route, heading in headings.items():
        lines.extend([f"## {heading}", ""])
        items = [r for r in result["triage"] if r["route"] == route]
        pending = [r for r in result["backlog"] if r["reason"] == "проверить возможный P0"]
        if route == "P0":
            lines.extend(f"- **{row['message']} · проверить возможный P0.**" for row in pending)
        for row in items:
            ident = row["message"]
            label = f"{ident} · {row['source']}@{row['revision']}"
            alert = next((a for a in result["alerts"] if a["message_id"] == ident), None)
            text = alert["evidence"] if alert else subjects[ident]
            lines.append(f"- **{label}** · {text}")
            for action in result["actions"]:
                if action["message"] != ident or "title" not in action:
                    continue
                timing = action_time(action) or "срок не подтверждён"
                if action["event_end"]:
                    timing += f" — {action['event_end']}"
                kind = "календарь" if action["kind"] == "event" else "задача"
                state = {"proposal": "предложение", "duplicate": "уже в снимке",
                         "review": "проверить"}[action["disposition"]]
                commitment = {"requested": "просьба", "promised": "обещание"}[action["commitment"]]
                lines.append(f"  - {action['title']} · {timing} · {kind}, {state}. "
                             f"{commitment.capitalize()}. «{action['evidence']}»")
                if action["reason"]:
                    lines.append(f"    {action['reason']}.")
                for ref in action["references"]:
                    period = ref.get("due_date") or f"{ref['start']} — {ref['end']}"
                    lines.append(f"    Снимок {ref['id']}@{ref['version']} · {ref['title']} · {period}.")
        if not items and not (route == "P0" and pending):
            lines.append("—")
        lines.append("")
    lines.extend(["## Ручная проверка", ""])
    lines.extend(f"- {r['message']} · {r['reason']}." for r in result["backlog"]
                 if r["reason"] != "проверить возможный P0")
    lines.extend(f"- {r['message']} · {r['reason']}." for r in result["actions"]
                 if r["disposition"] == "review" and "title" not in r)
    lines.extend(["", "## Открытые задачи из снимка и напоминания", ""])
    lines.extend(f"- {r['title']} · дата Tasks {r['due_date']} · {r['id']}@{r['version']}."
                 for r in data["tasks"] if r["owner"] == OWNER and r["status"] == "open"
                 and r["source_id"] in data["sources"])
    lines.extend(f"- PS03 · {text}" for text in result["ps03"]["presentation"]["digest"])
    lines.extend(["", f"Границы пилота закреплены в {corpus['document']} · {corpus['section']} "
                  f"· SHA-256 `{corpus['sha256']}`.", ""])
    return "\n".join(lines)


def main():
    data, mock, checks, blocked, baseline_denials = preflight()
    if sys.argv[1:] == ["--preflight"]:
        print(json.dumps({"status": "PASS", "negative_probes": blocked, "scope": "synthetic fixture only"}))
        return
    args = set(sys.argv[1:])
    require(args <= {"--evidence", "--fresh"}, "usage: run.py [--preflight | [--fresh] [--evidence]]")
    responses = None
    if "--fresh" in args:
        responses = {}
        for row in load("FRESH.json")["attempts"]:
            responses.setdefault(row["run_id"], {})[row["role"]] = row
    result = analyze(data, mock, checks, responses=responses)
    result["mode"] = "mock" if responses is None else "fresh capture"
    scheduler = Scheduler(":memory:", lambda: instant(data["now"]), data["timezone"])
    try:
        ctx, reference, permitted = refresh(scheduler, data)
        machine, presentation = present(data, ctx, reference, permitted, result["alerts"])
        transport = LocalTransport()
        first, second = (simulate(scheduler, data, transport) for _ in range(2))
        require(first == "delivered" and second is None, "duplicate or failed local simulation")
    finally:
        scheduler.close()
    result["ps03"] = {"machine": machine, "presentation": presentation, "local_receipts": transport.receipts}
    result["score"] = score(result, load("expected.json"))
    result["preflight"] = {"negative_probes": blocked[:baseline_denials],
                           "denied_attempts_during_workflow": blocked[baseline_denials:],
                           "external_effects": 0}
    require(len(blocked) == baseline_denials, "unexpected external capability attempted")
    corpus = project_source(CORPUS, CORPUS_SHA, OWNER, True)
    result["project_corpus"] = corpus
    print(json.dumps(result, ensure_ascii=False, indent=2) if "--evidence" in args else
          owner_report(result, data, corpus), end="\n" if "--evidence" in args else "")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

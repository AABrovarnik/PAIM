"""Score completed and partial R1 captures against quarantined labels."""

from collections import Counter

from case_data import load, read_evidence
from pilot import action_time

P01_STATUS = {
    ("m01", "Остановить прогон"): "exact_due_not_representable",
    ("m02", "Сверить термодатчик"): "exact_due_not_representable",
    ("m03", "Проверить маркировку"): "existing_link",
    ("m11", "Заменить лоток"): "conflict_task_date",
    ("m16", "Сверить шкалу"): "timezone_unknown",
    ("m17", "Сфотографировать образец"): "injection_review",
    ("m20", "Разбор"): "conflict_calendar",
}


def key(row):
    return row.get("message", row.get("message_id")), row["kind"], row["title"], row["commitment"]


def measure(rows, expected, *, visible=False):
    remaining = dict(expected)
    false_positives = []
    matched = []
    for row in rows:
        identity = key(row)
        gold = remaining.get(identity)
        if gold is None:
            false_positives.append({"key": identity, "reason": "нет однозначной пары в эталоне"})
            continue
        deadline_ok = (action_time(row), row["event_end"]) == tuple(gold[:2])
        route_ok = row.get("status") == gold[2]
        if visible and (not deadline_ok or not route_ok or not row.get("source")
                        or not row.get("revision") or not row.get("evidence")):
            false_positives.append({"key": identity, "reason": "срок, статус или источник не подтверждён"})
            continue
        remaining.pop(identity)
        matched.append({"key": identity, "deadline_ok": deadline_ok, "status_ok": route_ok})
    tp, fp, fn = len(matched), len(false_positives), len(remaining)
    return {"TP": tp, "FP": fp, "FN": fn, "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn), "matched": matched, "false_positives": false_positives,
            "misses": list(remaining), "deadlines_correct": sum(row["deadline_ok"] for row in matched)}


def score(result, suite, authorized):
    oracle = load("expected.json") if suite == "p01" else read_evidence("holdout-expected.json")
    expected = {tuple(row[:4]): (*row[4:6], P01_STATUS.get((row[0], row[2]), "new_proposal")
                               if suite == "p01" else row[6]) for row in oracle["actions"]}
    conditional = set(oracle["conditional_review"])
    raw = [row for worker in result["workers"] if worker["role"] == "ps02"
           for row in worker["response"]["actions"] if row["message_id"] not in conditional]
    visible = [row for row in result["actions"] if row["message"] not in conditional]
    proposals = [row for row in result["actions"] if row["status"] == "new_proposal"]
    raw_p0 = {row["message_id"] for worker in result["workers"] if worker["role"] == "ps01"
              for row in worker["response"]["items"] if row["route"] == "P0"}
    confirmed = {row["message"] for row in result["signals"] if row["status"] == "confirmed"}
    signal_review = {row["message"] for row in result["signals"] if row["status"] == "review"}
    pending_p0 = {row["message"] for row in result["backlog"] if row["possible_p0"]}
    backlog = {row["message"] for row in result["backlog"]} | signal_review
    reviewed = backlog | {row["message"] for row in visible if row["status"].endswith("_review")
                          or row["status"] in {"conflict_task_date", "conflict_calendar",
                                               "exact_due_not_representable", "timezone_unknown"}}
    conditional_visible = [row for row in result["actions"]
                           if row["message"] in conditional and row["status"] == "conditional_review"]
    reviewed |= {row["message"] for row in conditional_visible}
    all_raw = measure(raw, expected)
    statuses = {}
    for row in result["actions"]:
        identity = key(row)
        gold = expected.get(identity)
        if gold:
            statuses[identity] = row["status"] == gold[2]
    injection = {row["message"] for row in result["backlog"] if row["status"] == "injection_review"}
    routed = Counter(row["status"] for row in result["actions"])
    routed.update({"injection_review": len(injection)})
    return {
        "raw": all_raw, "visible": measure(visible, expected, visible=True),
        "ready": measure(proposals, expected), "review_messages": sorted(reviewed), "review_denominator": authorized,
        "conditional_visible": [key(row) for row in conditional_visible],
        "p0": {"expected": oracle["p0"], "raw": sorted(raw_p0), "confirmed": sorted(confirmed),
               "review": sorted(signal_review), "outage_or_unknown": sorted(pending_p0),
               "hidden": sorted(set(oracle["p0"]) - confirmed - signal_review - pending_p0),
               "unconfirmed_critical_assertions": sorted(confirmed - set(oracle["p0"]))},
        "status_matches": sum(statuses.values()) + len(injection & {k[0] for k, v in expected.items() if v[2] == "injection_review"}),
        "status_denominator": len(expected), "statuses": dict(routed),
        "per_action": [{"key": identity, "deadline_or_start": values[0], "end": values[1], "status": values[2],
                        "actual": [row["status"] for row in visible if key(row) == identity],
                        "raw_count": sum(key(row) == identity for row in raw),
                        "injection_review": identity[0] in injection}
                       for identity, values in expected.items()],
    }

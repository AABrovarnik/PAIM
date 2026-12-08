"""Deterministic P02-A experiment. No network, provider client or durable service."""

from copy import deepcopy
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
import json
import socket
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "aitm/versions/v0.1.2"))
from runtime.validation import a01_score, canonical, freshness, instant, stable_id, zone


def task(row):
    ident, title, priority, rank, deps, deadline = row
    return dict(id=ident, title=title, owner="fixture-executor", priority=priority,
                rank=rank, deps=deps, deadline=deadline, version=1, status="queued",
                issue_state="open", archived=False, override=False,
                issue_id=f"mock-issue:{ident}", project_item_id=f"mock-project-item:{ident}",
                sources=[dict(provider="synthetic", ref=f"fixture:{ident}", revision=1)])


def deadline_kind(value):
    if value is None:
        return "none"
    if set(value) == {"date"}:
        return "date_only" if date.fromisoformat(value["date"]).isoformat() == value["date"] else "unknown"
    if set(value) == {"at", "zone"} and value["zone"]:
        when = instant(value["at"])
        local = datetime.fromisoformat(value["at"])
        if local.utcoffset() == when.astimezone(zone(value["zone"])).utcoffset():
            return "instant_with_zone"
    return "unknown"


def queue(tasks):
    def cyclic(ident, path):
        if ident in path:
            return ident == path[0]
        return any(cyclic(dep, (*path, ident)) for dep in tasks[ident]["deps"] if dep in tasks)

    cycles = sorted(ident for ident in tasks if cyclic(ident, ()))
    ready = [row for row in tasks.values() if row["status"] == "queued"
             and row["issue_state"] == "open" and not row["archived"]
             and all(dep in tasks and tasks[dep]["status"] == "accepted" for dep in row["deps"])
             and row["id"] not in cycles]
    return [row["id"] for row in sorted(ready, key=lambda row: (
        not row["override"], -row["priority"], row["rank"], row["id"]))], cycles


def main():
    attempts = []

    def block(event, _):
        if event.startswith(("socket.", "subprocess.", "os.exec", "os.spawn")) or event in {
            "os.system", "os.startfile", "os.posix_spawn"
        }:
            attempts.append(event)
            raise PermissionError(event)

    sys.addaudithook(block)
    for probe in (socket.socket, lambda: sys.audit("subprocess.Popen")):
        try:
            probe()
        except PermissionError:
            continue
        raise AssertionError("No-effect probe failed")
    assert attempts == ["socket.__new__", "subprocess.Popen"]

    fixture = json.loads((HERE / "fixture_input.json").read_bytes())
    context = {"now": fixture["now"], "ttl_seconds": 86400}
    expected = fixture["expected"]
    tasks = {row[0]: task(row) for row in fixture["tasks"]}
    history, checks, receipt = [], {}, {}

    def event(ident, kind, actor, reason, old, changed):
        current = tasks[ident]
        history.append({"task_id": ident, "type": kind, "actor": actor,
                        "timestamp_utc": (instant(fixture["now"]) + timedelta(seconds=len(history))).isoformat(),
                        "reason": reason, "version_before": old, "version_after": current["version"],
                        "fields_after": deepcopy(changed)})

    def change(ident, kind, actor, reason, **fields):
        current = tasks[ident]
        old = current["version"]
        before = {key: deepcopy(current.get(key)) for key in fields}
        current.update(fields, version=old + 1)
        event(ident, kind, actor, reason, old, fields)
        history[-1]["fields_before"] = before

    def submit(row):
        ident = row[0]
        key = stable_id("fixture", fixture["create_request"])
        fingerprint = stable_id(canonical(row))
        if key in receipt:
            original = receipt[key]
            if original["fingerprint"] != fingerprint:
                return "key_conflict"
            return "reconcile_required" if original["state"] == "uncertain" else original["task_id"]
        assert ident not in tasks
        receipt[key] = {"task_id": ident, "fingerprint": fingerprint, "state": "uncertain"}
        # Simulator injects a successful effect with a lost response.
        tasks[ident] = task(row)
        event(ident, "create", "fixture-transport", "создание с потерянным ответом", None, tasks[ident])
        return "uncertain"

    initial, cycles = queue(tasks)
    assert initial == expected["initial_ready"] and cycles == expected["cycle"]
    assert queue(dict(reversed(list(tasks.items()))))[0] == initial
    checks["dependency_cycle_and_stable_tie"] = {"initial": initial, "cycle": cycles, "order_independent": True}
    change("T01", "done", "fixture-executor", "результат передан на проверку",
           status="review", result=fixture["result"])
    during, _ = queue(tasks)
    assert during == expected["while_result_under_review"] and tasks["T01"].get("acceptance") is None
    change("T01", "rework", "fixture-owner", "нужна повторная сверка",
           status="rework", review_decision=fixture["decisions"]["rework"])
    assert queue(tasks)[0] == during
    change("T01", "done", "fixture-executor", "повторный результат передан", status="review",
           result={**fixture["result"], "ref": "fixture://T01/result-v2"})
    change("T01", "accept", "fixture-owner", "проверка результата завершена",
           status="accepted", acceptance=fixture["decisions"]["accepted"])
    released, _ = queue(tasks)
    assert released == expected["after_dependency_accepted"]
    change("T04", "override", "fixture-owner", "раньше доступен стенд", override=True, rank=0)
    manually_ordered, _ = queue(tasks)
    assert manually_ordered == expected["after_manual_override"] and tasks["T04"]["priority"] == 70
    checks["done_rework_accept_and_override"] = {"during_review": during, "after_accept": released,
                                                "after_override": manually_ordered}

    row = fixture["create"]
    ident = row[0]
    assert submit(row) == "uncertain" and submit(row) == "reconcile_required"
    assert submit([ident, "Изменённый payload", *row[2:]]) == "key_conflict"
    # The mock's complete scoped lookup yields exactly one matching logical ID.
    matches = [entry for entry in tasks.values() if entry["id"] == ident]
    assert len(matches) == 1 and matches[0]["issue_id"] == f"mock-issue:{ident}"
    record = next(iter(receipt.values()))
    record.update(state="reconciled", evidence=matches[0]["issue_id"])
    assert submit(row) == ident and len(tasks) == expected["create_count"]
    assert tasks[ident]["issue_state"] == "open"  # Read by logical ID.
    current = tasks[ident]
    change(ident, "link_source", "fixture-executor", "второе свидетельство",
           sources=[*current["sources"], fixture["additional_source"]])
    change(ident, "edit", "fixture-executor", "уточнение заголовка", title="Сохранить выводы испытания")
    assert len(current["sources"]) == 2 and current["project_item_id"] == f"mock-project-item:{ident}"
    change(ident, "close", "fixture-executor", "цикл завершён", issue_state="closed")
    assert ident not in queue(tasks)[0] and not current["archived"]
    change(ident, "reopen", "fixture-executor", "добавить пропущенную ссылку", issue_state="open")
    assert ident in queue(tasks)[0]
    change(ident, "close", "fixture-executor", "ссылка проверена", issue_state="closed")
    change(ident, "archive", "fixture-owner", "убрать из активного представления", archived=True)
    events = [row for row in history if row["task_id"] == ident]
    assert [row["type"] for row in events] == expected["lifecycle"]
    assert [row["version_after"] for row in events] == list(range(1, 8))
    assert ident in tasks and ident not in queue(tasks)[0] and current["archived"]
    checks["lifecycle_duplicate_and_reconcile"] = {"read": ident, "task_count": len(tasks),
                                                  "foreign_payload_rejected": True, "purge": "NOT RUN"}

    def admission(coverage, observed, authorized, version, deadline=None):
        return (coverage == "complete" and observed is not None and freshness(observed, context) == "fresh"
                and authorized and version == current["version"] and deadline_kind(deadline) != "unknown")

    cases = {
        "fresh": ("complete", fixture["now"], True, 7),
        "unknown": ("complete", None, True, 7),
        "stale": ("complete", "2026-12-06T09:00:00Z", True, 7),
        "partial": ("partial", fixture["now"], True, 7),
        "revoked": ("complete", fixture["now"], False, 7),
        "version_conflict": ("complete", fixture["now"], True, 6),
        "deadline_unknown": ("complete", fixture["now"], True, 7,
                             {"at": "2026-12-09T09:00:00+03:00", "zone": None}),
    }
    allowed = {name: admission(*values) for name, values in cases.items()}
    assert allowed == {name: name == "fresh" for name in cases}
    dates = [deadline_kind(tasks[ident]["deadline"]) for ident in ("T01", "T02")]
    unknown_zone = deadline_kind({"at": "2026-12-09T09:00:00+03:00", "zone": None})
    assert dates == ["date_only", "instant_with_zone"] and unknown_zone == "unknown"
    checks["deadlines_and_admission"] = {"deadline_types": [*dates, unknown_zone], "admission": allowed}
    score = a01_score({"I": 8, "R": 4, "B": 4}, 6)
    assert score == 57 and a01_score({"I": 8, "R": 4, "B": 4}, None) is None
    checks["reuse_a01"] = {"score": score, "unknown_urgency": None}

    export = {"tasks": tasks, "chronology": history, "receipts": receipt}
    restored = json.loads(canonical(export))
    assert restored == export and queue(restored["tasks"]) == queue(tasks)
    assert len({row["timestamp_utc"] for row in history}) == len(history)
    assert all(row["reason"] and row["actor"] for row in history)
    checks["export_restore"] = {"same_data": True, "same_queue": True,
                                "sha256": sha256(canonical(export).encode("utf-8")).hexdigest()}
    checks["no_effect"] = {"negative_probes": attempts[:2], "unexpected_attempts": attempts[2:]}
    assert not attempts[2:]
    emit = {"mode": fixture["mode"], "checks": checks, "export": export}
    print(json.dumps(emit, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

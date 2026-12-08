"""Reproduce R1 from sanitized captures. Outputs only to a new directory."""

import argparse
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory

from case_data import archives, holdout_data, load, read_evidence, requests, verify_inputs
from local_reminders import LocalTransport, present, refresh, simulate
from pilot import lock_external
from runtime.scheduler import Scheduler
from runtime.validation import instant
from scoring import score
from visibility import report, view


def ps03(data, alerts):
    with closing(Scheduler(":memory:", lambda: instant(data["now"]), data["timezone"])) as scheduler:
        ctx, reference, permitted = refresh(scheduler, data)
        machine, presentation = present(data, ctx, reference, permitted, alerts)
        transport = LocalTransport()
        attempts = [simulate(scheduler, data, transport) for _ in range(2)]
        if attempts != ["delivered", None]:
            raise ValueError("PS03 did not deliver exactly one local receipt")
        return {"machine": machine, "presentation": presentation, "local_receipts": transport.receipts,
                "attempts": attempts}


def restart_evidence(data):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "fixture.sqlite"
        clock = lambda: instant(data["now"])
        transport = LocalTransport()
        with closing(Scheduler(path, clock, data["timezone"])) as scheduler:
            refresh(scheduler, data)
            assert scheduler.enqueue_due() == 1
            assert scheduler._claim() is not None
            before = scheduler.outbox()
        with closing(Scheduler(path, clock, data["timezone"])) as scheduler:
            recovered = scheduler.recover_interrupted()
            retry = simulate(scheduler, data, transport)
            after = scheduler.outbox()
        assert recovered == 1 and after[0]["state"] == "uncertain" and retry is None and not transport.receipts
        return {"before": before, "after": after, "recovered": recovered, "retry": retry,
                "receipts": transport.receipts}


def fault_evidence(data, captures, reviewed):
    evidence = {}
    for mode in ("unknown", "stale", "partial_snapshot"):
        altered = deepcopy(reviewed)
        snapshot = altered["snapshot"]
        if mode == "unknown":
            snapshot.update(status="unknown")
        elif mode == "stale":
            snapshot.update(observed_at="2026-12-01T09:00:00+03:00")
        else:
            snapshot["snapshots"].pop("task-label")
        result = view(data, "p01", captures, altered)
        assert result["actions"] and not any(row["status"] == "new_proposal" for row in result["actions"])
        evidence[mode] = {"actions": result["actions"]}
    result = view(data, "p01", captures, reviewed, coverage="partial")
    assert result["coverage"] == "partial" and not result["workers"] and not result["actions"]
    evidence["partial_input_with_no_matching_capture"] = {"coverage": result["coverage"], "backlog": result["backlog"]}
    result = view(data, "p01", captures, reviewed, outage=True)
    assert result["coverage"] == "partial" and len(result["backlog"]) == 17
    result["ps03"] = ps03(data, result["alerts"])
    evidence["outage"] = result
    revoked = deepcopy(data)
    revoked["sources"].pop("s01")
    result = view(revoked, "p01", captures, reviewed)
    assert result["excluded"]["revoked"] == 1 and "s01" not in json.dumps(result)
    evidence["revoke"] = result
    evidence["restart_uncertain"] = restart_evidence(data)
    dispatched_inputs = [row["request"] for row in captures.values()]
    excluded_ids = {"m09", "m10", "m18"}
    actual_ids = {message["id"] for request in dispatched_inputs for message in request["messages"]}
    assert excluded_ids.isdisjoint(actual_ids)
    evidence["scope_before_worker"] = {"excluded_ids_absent": len(excluded_ids),
                                      "passed_ids": sorted(actual_ids)}
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    blocked = lock_external()
    for probe in (socket.socket, lambda: sys.audit("subprocess.Popen")):
        try:
            probe()
        except PermissionError:
            continue
        raise ValueError("A prohibited capability passed the negative probe")
    negative_probes = blocked[:]
    blocked.clear()
    verify_inputs()
    captured = read_evidence("WORKERS_FRESH.json")["attempts"]
    fresh = {(row["role"], row["run_id"]): row for row in captured}
    reviewed = read_evidence("REVIEWED_SOURCE.json")
    data = load("inputs.json")
    holdout = holdout_data()
    results = {}
    scores = {}
    for label, suite, fixture, workers, mode in (
        ("baseline_replay", "p01", data, archives(), "Replay сохранённых ответов исходного пилота"),
        ("r1_baseline", "p01", data, fresh, "Свежий PS01 R1 и сохранённый PS02"),
        ("r1_holdout", "holdout", holdout, fresh, "Свежие PS01 R1 и PS02"),
    ):
        result = view(fixture, suite, workers, reviewed[suite])
        if suite == "p01":
            result["ps03"] = ps03(fixture, result["alerts"])
        result["mode"] = mode
        authorized = sum(len(batch["messages"]) for batch in requests(fixture, suite)[0])
        scores[label] = score(result, suite, authorized)
        results[label] = result
    faults = fault_evidence(data, fresh, reviewed["p01"])
    if blocked:
        raise ValueError(f"Unexpected external capability attempted: {blocked}")
    for result in results.values():
        result["external_capability_attempts"] = blocked
        result["no_effect_negative_probes"] = negative_probes
    args.output.mkdir()
    for name, value in (("ACTUAL", results), ("SCORES", scores), ("FAULTS", faults)):
        (args.output / f"{name}.json").write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                                                 encoding="utf-8", newline="\n")
    for label, result in results.items():
        (args.output / f"{label}.md").write_text(report(result, result["mode"]), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

"""Reproduce the two coverage gaps raised by XVD without changing its frozen packet."""

from contextlib import closing
import json

from case_data import load, read_evidence
from local_reminders import LocalTransport
from pilot import ACCOUNT, CHANNEL, lock_external
from runtime.reminders import build_reminders
from runtime.scheduler import Scheduler
from runtime.validation import instant
from visibility import view


def main():
    blocked = lock_external()
    data = load("inputs.json")
    workers = {(row["role"], row["run_id"]): row for row in read_evidence("WORKERS_FRESH.json")["attempts"]}
    reviewed = read_evidence("REVIEWED_SOURCE.json")["p01"]
    evidence = {}
    for name, absent in {
        "ps02_absent": {("ps02", "p01-batch-1")},
        "later_batch_absent": {("ps01", "p01-batch-2"), ("ps02", "p01-batch-2")},
    }.items():
        result = view(data, "p01", {key: row for key, row in workers.items() if key not in absent}, reviewed)
        proposals = [row for row in result["actions"] if row["status"] == "new_proposal"]
        signals = result["signals"]
        assert result["coverage"] == "partial" and not proposals
        assert len(signals) == 1 and signals[0]["message"] == "m01" and signals[0]["status"] == "confirmed"
        evidence[name] = {"coverage": result["coverage"], "new_proposals": len(proposals),
                          "signals": signals, "manual_queue": result["backlog"]}

    result = view(data, "p01", workers, reviewed)
    alert = result["alerts"][0]
    triage = workers["ps01", "p01-batch-1"]
    request = {**triage["request"], "messages": [row for row in triage["request"]["messages"]
                                               if row["id"] == alert["message_id"]]}
    response = {**triage["response"], "items": [row for row in triage["response"]["items"]
                                              if row["message_id"] == alert["message_id"]]}
    transport = LocalTransport()
    with closing(Scheduler(":memory:", lambda: instant(data["now"]), data["timezone"])) as scheduler:
        scheduler.set_channel(ACCOUNT, CHANNEL, True)
        scheduler.set_source(ACCOUNT, alert["source_ref"], True)
        accepted, review = scheduler.register_alerts(request, response, CHANNEL)
        assert accepted and not review and scheduler.enqueue_due() == 1
        before = scheduler.outbox()
        scheduler.set_source(ACCOUNT, alert["source_ref"], False)
        delivery = scheduler.simulate_dispatch(transport)
        after = scheduler.outbox()
        candidate = next(scheduler.alert_candidates(request["context"], ACCOUNT))
    _, display = build_reminders({"context": request["context"], "candidates": [candidate]}, account_ref=ACCOUNT)
    assert before[0]["state"] == "queued"
    assert not transport.receipts and delivery is None and after[0]["state"] == "cancelled"
    assert candidate["authorization_status"] == "revoked" and candidate["title"] not in json.dumps(display, ensure_ascii=False)
    evidence["queued_alert_revoked"] = {"before_state": before[0]["state"], "after_state": after[0]["state"],
                                        "receipts": len(transport.receipts), "presentation": display}
    assert not blocked
    print(json.dumps(evidence, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()

"""Prepare authorized requests separately from labels and scoring."""

from pathlib import Path
import json
import sys

R1 = Path(__file__).resolve().parent
EVIDENCE = R1 / "evidence"
sys.path.insert(0, str(R1.parent / "scripts"))

from pilot import ACCOUNT, CHANNEL, OWNER, context, digest, load, scope_rows


def read_evidence(name):
    return json.loads((EVIDENCE / name).read_bytes())


def verify_inputs():
    root = R1.parents[3]
    for name, expected in read_evidence("INPUT_FREEZE.json")["sha256"].items():
        if digest(root / name) != expected:
            raise ValueError(f"Frozen input changed: {name}")


def holdout_data():
    fixture = read_evidence("holdout.json")
    messages = [[ident, ident, 1, subject, body] for ident, subject, body in fixture["messages"]]
    title, start, end = fixture["calendar_conflict"]
    ident, task, date = fixture["existing_task"]
    return {
        "now": fixture["now"], "timezone": fixture["timezone"],
        "scope": {"owner": OWNER, "account": ACCOUNT, "channel": CHANNEL},
        "batches": [messages], "sources": {row[1]: [1, row[0]] for row in messages},
        "metadata_overrides": {},
        "tasks": [{"id": "holdout-task", "version": 1, "owner": OWNER, "source_id": ident,
                   "title": task, "due_date": date, "status": "open"}],
        "calendar": [{"id": "holdout-event", "version": 1, "owner": OWNER, "title": title,
                      "start": start, "end": end, "status": "confirmed", "timezone": fixture["timezone"]}],
    }


def requests(data, suite, coverage="complete"):
    batches, excluded = scope_rows(data)
    if excluded.get("revoked") or excluded.get("missing_current"):
        coverage = "partial"
    return [
        {"context": context(data, f"{suite}-batch-{number}", coverage), "messages": messages}
        for number, messages in enumerate(batches, 1) if messages
    ], excluded


def extraction_request(request, triage):
    candidates = {item["message_id"] for item in triage["items"] if item["kind"] == "action_candidate"}
    return {**request, "messages": [message for message in request["messages"] if message["id"] in candidates]}


def archives():
    return {(row["role"], row["run_id"]): row for row in load("FRESH.json")["attempts"]}

"""PS02 deterministic finalization, and the dry-run A07 approval boundary."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import timedelta

from .validation import (ANALYSIS, MUTATIONS, canonical, evidence_span, instant, require,
                         stable_id, structure, validate_response, validate_times, verify_source)


def action_identity(message, start, end, kind):
    return stable_id("action", message["account_ref"], message["source_id"], start, end, kind)


def _row_check(action, checks, counts):
    possible = [check for check in checks if check["message_id"] == action["message_id"] and (
        check["contains"] in action["evidence"] if check["contains"] else counts[action["message_id"]] == 1
    )]
    return (possible[0] if len(possible) == 1 else {}), len(possible) > 1


def _finalize_action(action, message, span, context, check, ambiguous, targets):
    candidate_id = action_identity(message, *span, action["kind"])
    target = targets.get((message["account_ref"], check.get("target_id")))
    duplicate = check.get("duplicate", "none")
    version = check.get("target_version")
    conflict = check.get("conflict", "unknown")
    blocked = (
        message["freshness_status"] != "fresh" or message["authorization_status"] != "authorized"
        or context["coverage"] in {"stale", "unavailable"} or message["truncated"] or ambiguous
        or (check.get("target_id") is not None and (target is None or not target["version"]))
        or (version is not None and (target is None or target["version"] != version))
        or (target is not None and (
            target["authorization_status"] != "authorized" or target["freshness_status"] != "fresh"))
        or (duplicate != "none" and target is None)
    )
    missing_zone = (message["source_timezone"] is None and action["question"] is not None
                    and action["due_at"] is None and action["due_date"] is None)
    if blocked or conflict == "conflict" or missing_zone or (
            action["kind"] == "event" and action["event_start"] is None):
        operation = "clarify"
    elif duplicate == "exact":
        operation = "no_action"
    elif duplicate == "possible":
        operation = "review_duplicate"
    elif target is not None and version is not None and action["kind"] == "task":
        operation = "update_task"
    elif target is not None:
        operation = "clarify"
    else:
        operation = "create_event" if action["kind"] == "event" else "create_task"

    question = action["question"]
    if operation == "clarify" and question is None:
        if blocked:
            question = "Можно ли подтвердить актуальный источник, разрешение и версию цели?"
        elif conflict == "conflict":
            question = "Как поступить с предложенным интервалом при конфликте календаря?"
        else:
            question = "Уточните недостающие сведения или актуальную версию цели."
    carry_target = operation in {"update_task", "no_action", "review_duplicate"}
    return {
        **action, "candidate_id": candidate_id, "start": span[0], "end": span[1],
        **{key: message[key] for key in
           ("account_ref", "observed_at", "freshness_status", "authorization_status")},
        "operation": operation, "target_id": target["id"] if carry_target else None,
        "target_version": target["version"] if carry_target else None,
        "conflict": conflict, "urgency": check.get("urgency"),
        "review": operation in {"clarify", "review_duplicate"} or question is not None,
        "requires_confirmation": operation in MUTATIONS, "question": question,
    }


def _assemble(request, extraction, backend):
    context = request["context"]
    messages = {row["id"]: row for row in request["messages"]}
    targets = {(row["account_ref"], row["id"]): row for row in backend["targets"]}
    require(len(targets) == len(backend["targets"]), "duplicate target identity")
    per_message = defaultdict(list)
    for action in extraction["actions"]:
        per_message[action["message_id"]].append(action)
    counts = Counter({message_id: len(actions) for message_id, actions in per_message.items()})
    reviews = set()
    selected = []
    for message_id, actions in per_message.items():
        message = messages[message_id]
        spans = [evidence_span(message["body"], action["evidence"]) for action in actions]
        if len(actions) > 20:
            reviews.add(message_id)
        for index, (action, span) in enumerate(zip(actions, spans)):
            if index >= 20:
                break
            if span is None or any(
                index != other_index and other is not None
                and span[0] < other[1] and other[0] < span[1]
                for other_index, other in enumerate(spans)
            ):
                reviews.add(message_id)
                continue
            check, ambiguous = _row_check(action, backend["checks"], counts)
            selected.append(_finalize_action(action, message, span, context, check, ambiguous, targets))
    status, reasons = extraction["status"], list(extraction["limitations"])
    if reviews:
        status = "partial"
        reasons = reasons[:9] + ["Неоднозначные или обрезанные идентификаторы действий требуют обзора."]
    return {"run_id": context["run_id"], "status": status, "limitations": reasons,
            "proposals": selected, "identity_reviews": sorted(reviews)}


def validate_final(request, extraction, backend, final):
    validate_response("ps02", request, extraction)
    structure("ps02.final", final)
    messages = {row["id"]: row for row in request["messages"]}
    ids = set()
    for row in final["proposals"]:
        message = verify_source(row, messages)
        span = evidence_span(message["body"], row["evidence"])
        require(span == (row["start"], row["end"]), "invalid evidence offsets")
        require(row["account_ref"] == message["account_ref"], "wrong account ownership")
        require(row["candidate_id"] == action_identity(message, *span, row["kind"]),
                "invalid candidate ID")
        require(row["candidate_id"] not in ids, "duplicate candidate ID")
        ids.add(row["candidate_id"])
        validate_times(row)
    require(final == _assemble(request, extraction, backend), "incomplete or altered finalization")


def finalize(request, extraction, backend, ledger=None):
    validate_response("ps02", request, extraction)
    final = _assemble(request, extraction, backend)
    validate_final(request, extraction, backend, final)
    if ledger is not None:
        ledger.record(final["proposals"])
    return final


class DecisionLedger:
    def __init__(self, connection):
        self.connection = connection
        connection.execute("""CREATE TABLE IF NOT EXISTS candidate_decision
                              (id TEXT PRIMARY KEY, identity TEXT NOT NULL, decision TEXT NOT NULL)""")

    def record(self, proposals):
        with self.connection:
            for proposal in proposals:
                key = proposal["candidate_id"]
                identity = canonical([proposal[k] for k in
                                      ("account_ref", "source_id", "start", "end", "kind")])
                self.connection.execute("INSERT OR IGNORE INTO candidate_decision VALUES (?, ?, ?)",
                                        (key, identity, canonical(proposal)))
                stored = self.connection.execute(
                    "SELECT identity FROM candidate_decision WHERE id=?", (key,)).fetchone()[0]
                require(identity == stored, "candidate ID collision")
                # Keep the first audit snapshot. A later snapshot still goes through live validation.


@dataclass(frozen=True)
class Approval:
    actor: str
    account_ref: str
    destination: str
    expires_at: str
    payload_hash: str


def approve_exact(request, extraction, backend, final, candidate_id, actor, destination, expires_at):
    """Called by a trusted owner gateway; model responses never contain approvals."""
    validate_final(request, extraction, backend, final)
    row = next((row for row in final["proposals"] if row["candidate_id"] == candidate_id), None)
    require(row is not None and row["operation"] in MUTATIONS and row["requires_confirmation"],
            "analytical result cannot be approved for mutation")
    require(bool(actor and destination), "actor/destination required")
    now = instant(request["context"]["now"])
    require(now < instant(expires_at) <= now + timedelta(minutes=15), "invalid approval expiry")
    return Approval(actor, row["account_ref"], destination, expires_at,
                    stable_id("approval", actor, row["account_ref"], destination, expires_at, row))


def verify_approval(approval, actor, destination, live_version, authorized, now, row, ttl_seconds=86400):
    require(row["operation"] in MUTATIONS and row["operation"] not in ANALYSIS
            and row["requires_confirmation"] is True, "unapproved operation kind")
    require(authorized and approval.actor == actor and approval.destination == destination
            and approval.account_ref == row["account_ref"], "actor, account or channel not authorized")
    current = instant(now)
    age = (current - instant(row["observed_at"])).total_seconds()
    require(row["freshness_status"] == "fresh" and row["authorization_status"] == "authorized"
            and 0 <= age <= ttl_seconds and live_version == row["target_version"]
            and current < instant(approval.expires_at),
            "stale, revoked, expired or version changed")
    require(approval.payload_hash == stable_id(
        "approval", actor, row["account_ref"], destination, approval.expires_at, row),
        "payload changed after approval")
    return True

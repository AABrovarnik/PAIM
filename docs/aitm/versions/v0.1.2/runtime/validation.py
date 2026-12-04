"""Cross-field validation for the local v0.1.1 reference runtime."""

from collections import Counter
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jsonschema import Draft202012Validator, FormatChecker


class Invalid(ValueError):
    """Contract violation before any simulated effect."""


SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
FORMATS = FormatChecker()
MUTATIONS = {"create_task", "update_task", "create_event"}
ANALYSIS = {"no_action", "clarify", "review_duplicate"}


def require(test, message):
    if not test:
        raise Invalid(message)


@lru_cache
def validator(name):
    require({"date", "date-time"} <= FORMATS.checkers.keys(), "format dependencies missing")
    schema = json.loads((SCHEMAS / f"{name}.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FORMATS)


def schema_errors(name, value):
    return [f"{error.json_path}: {error.message}" for error in validator(name).iter_errors(value)]


def structure(name, value):
    errors = schema_errors(name, value)
    require(not errors, "; ".join(errors))


def instant(value):
    require(isinstance(value, str) and FORMATS.conforms(value, "date-time"),
            "invalid RFC3339 instant")
    return datetime.fromisoformat(value.upper()).astimezone(timezone.utc)


def zone(value):
    try:
        return ZoneInfo(value)
    except (TypeError, ValueError, ZoneInfoNotFoundError) as error:
        raise Invalid("invalid IANA timezone") from error


def canonical(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def stable_id(*parts):
    return sha256(canonical(parts).encode("utf-8")).hexdigest()


def freshness(observed_at, context):
    age = (instant(context["now"]) - instant(observed_at)).total_seconds()
    if age < 0:
        return "unknown"
    return "fresh" if age <= context["ttl_seconds"] else "stale"


def validate_request(role, request):
    structure(f"{role}.request", request)
    context = request["context"]
    zone(context["timezone"])
    if role == "ps03":
        rows = request["candidates"]
        identities = [row["candidate_id"] for row in rows]
    else:
        rows = request["messages"]
        identities = [row["id"] for row in rows]
        sources = [(row["account_ref"], row["source_id"]) for row in rows]
        require(len(set(sources)) == len(sources), "duplicate account/source identity")
    require(len(set(identities)) == len(identities), "duplicate request identity")
    for row in rows:
        require(row["freshness_status"] == freshness(row["observed_at"], context),
                "invalid trusted freshness")
        if row.get("source_timezone") is not None:
            zone(row["source_timezone"])
        if role == "ps03" and row["channel_authorized"]:
            require(row["channel"] is not None and row["authorization_status"] == "authorized",
                    "inconsistent channel authorization")


def validate_header(request, output):
    context = request["context"]
    require(output["run_id"] == context["run_id"], "run_id mismatch")
    if context["coverage"] != "complete" or any(m["truncated"] for m in request.get("messages", [])):
        require(output["status"] in {"partial", "blocked"} and output["limitations"],
                "incomplete coverage or source truncation omitted")
    if output["status"] != "ok":
        require(output["limitations"], "partial/blocked reason missing")


def verify_source(row, messages, allow_null=False):
    message = messages.get(row["message_id"])
    require(message is not None and row["source_id"] == message["source_id"],
            "foreign or mismatched source")
    quote, body = row["evidence"], message["body"]
    if not body and allow_null:
        require(quote is None, "empty body evidence must be null")
    else:
        require(bool(quote) and quote in body, "fabricated evidence")
    return message


def evidence_span(body, quote):
    start = body.find(quote)
    if start < 0 or body.find(quote, start + 1) >= 0:
        return None
    return start, start + len(quote)


def validate_times(row):
    if row["due_tz"] is not None:
        tz = zone(row["due_tz"])
        if row["due_at"] is not None:
            value = datetime.fromisoformat(row["due_at"].upper())
            require(value.utcoffset() == value.astimezone(tz).utcoffset(),
                    "deadline offset conflicts with IANA timezone")
    if row["event_start"] is not None:
        require(instant(row["event_start"]) < instant(row["event_end"]), "invalid event interval")


def reminder_decision(candidate, context, *, with_reason=False):
    state = candidate["delivery_state"]
    permitted = (candidate["authorization_status"] == "authorized"
                 and candidate["channel_authorized"])
    if state in {"delivered", "suppressed"}:
        decision, reason = "suppress", state
    elif not permitted:
        decision, reason = "review", "restricted"
    elif state == "uncertain":
        decision, reason = "review", "uncertain"
    elif candidate["freshness_status"] != "fresh":
        decision, reason = "review", "freshness_" + candidate["freshness_status"]
    elif candidate["eligibility"] == "unknown":
        decision, reason = "review", "eligibility_unknown"
    elif candidate["eligibility"] in {"quiet", "deferred"}:
        decision, reason = "defer", candidate["eligibility"]
    elif instant(candidate["scheduled_at"]) > instant(context["now"]):
        decision, reason = "defer", "future"
    else:
        decision, reason = "notify", "ready"
    return (decision, reason if permitted else "restricted") if with_reason else decision


def validate_response(role, request, output, *, account_ref=None, trusted_facts=()):
    if role == "ps03":
        from .reminders import validate_machine

        validate_machine(request, output, account_ref=account_ref, trusted_facts=trusted_facts)
        return
    validate_request(role, request)
    structure(f"{role}.response", output)
    validate_header(request, output)
    messages = {message["id"]: message for message in request["messages"]}
    if role == "ps01":
        require(Counter(row["message_id"] for row in output["items"]) == Counter(messages.keys()),
                "foreign/duplicate/missing classification")
        for row in output["items"]:
            message = verify_source(row, messages, allow_null=True)
            require(not message["truncated"] or row["review"], "truncated message requires review")
        return
    for row in output["actions"]:
        message = verify_source(row, messages)
        validate_times(row)
        if row["event_start"] is None and row["kind"] == "event":
            require(row["question"] is not None, "unknown event interval requires question")
        require(bool(message["body"]), "empty source cannot be actionable")


def a01_score(components, urgency, manual=None):
    values = [components.get(key) for key in ("I", "R", "B")] + [urgency]
    require(set(components) <= {"I", "R", "B"}, "model score or urgency forbidden")
    require(all(val is None or type(val) is int and 0 <= val <= 10 for val in values),
            "A01 components must be integers in 0..10 or null")
    require(manual is None or type(manual) in {int, float} and 0 <= manual <= 100,
            "invalid manual priority")
    if manual is not None or any(val is None for val in values):
        return manual
    importance, risk, benefit, urgency = values
    return 3 * importance + 2.5 * urgency + 2.5 * risk + 2 * benefit

"""Offline Draft 2020-12 and contract checks for the frozen AITM corpus."""

import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jsonschema import Draft202012Validator, FormatChecker


HERE = Path(__file__).resolve().parent
AITM = HERE.parents[2]
ROOT = AITM.parents[1]
BASELINE = "3b18a07897e1291aeb69379a69dd524037d4af91"
FROZEN = "977df57ada1b4c445701a8f09ee965c12d7e0347"
CORPUS_BLOB = "3d2950b6c1fc3ddaa66ae2796c2fd89a43f8aa20"
CORPUS = HERE.parent / "FROZEN_CASES.json"
ROLES = ("ps01", "ps02", "ps03")
SCHEMAS = {
    (role, kind): AITM / "schemas" / f"{role}.{kind}.json"
    for role in ROLES for kind in ("request", "response")
}
FORMAT = FormatChecker()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def load(path):
    return json.loads(path.read_bytes())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    temporary.replace(path)


def verify_baseline():
    hashes = {}
    for path in [CORPUS, *sorted((AITM / "prompts").glob("*.md")), *SCHEMAS.values()]:
        rel = path.relative_to(ROOT).as_posix()
        ref = FROZEN if path == CORPUS else BASELINE
        spec = f"{ref}:{rel}"
        committed = git("show", spec)
        blob = git("rev-parse", spec).decode().strip()
        actual = path.read_bytes()
        if committed != actual.replace(b"\r\n", b"\n"):
            raise ValueError(f"Frozen file changed: {rel}")
        if path == CORPUS and blob != CORPUS_BLOB:
            raise ValueError("Unexpected frozen corpus blob")
        hashes[rel] = {"ref": ref, "blob": blob, "sha256_git": sha256(committed).hexdigest(),
                       "sha256_worktree_bytes": sha256(actual).hexdigest()}
    corpus = load(CORPUS)
    if (corpus["baseline"] != BASELINE
            or {c["id"] for c in corpus["cases"]} != {
                f"{role.upper()}-T{number:02}" for role in ROLES for number in range(1, 4)
            }
            or Counter(c["role"] for c in corpus["cases"]) != dict.fromkeys(ROLES, 3)
            or any(not c["id"].startswith(c["role"].upper()) for c in corpus["cases"])):
        raise ValueError("Unexpected baseline or corpus membership")
    return hashes, corpus["cases"]


def schema_errors(role, kind, instance):
    schema = load(SCHEMAS[role, kind])
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FORMAT)
    return [{"path": e.json_path, "keyword": e.validator, "message": e.message}
            for e in validator.iter_errors(instance)]


def timezone_errors(value, path="$"):
    errors = []
    if isinstance(value, list):
        for index, item in enumerate(value):
            errors.extend(timezone_errors(item, f"{path}[{index}]"))
    if isinstance(value, dict):
        for key, item in value.items():
            location = f"{path}.{key}"
            if key in {"timezone", "source_timezone", "due_tz"} and item is not None:
                try:
                    ZoneInfo(item)
                except (ZoneInfoNotFoundError, ValueError):
                    errors.append(f"{location}: unknown IANA time zone")
            else:
                errors.extend(timezone_errors(item, location))
    return errors


def source_errors(row, messages):
    msg = messages.get(row["message_id"])
    if msg is None or row["source_id"] != msg["source_id"]:
        return ["unknown or mismatched message/source ID"]
    quote = row["evidence"]
    if msg["body"] and (not quote or quote not in msg["body"]):
        return ["evidence must be a nonempty exact substring"]
    if not msg["body"] and quote is not None:
        return ["evidence must be null for an empty body"]
    return []


def paired_interval(row, start, end):
    first, last = row[start], row[end]
    return (first is None and last is None) or (
        first is not None and last is not None
        and datetime.fromisoformat(first.upper()) < datetime.fromisoformat(last.upper())
    )


def request_semantics(role, request):
    errors = timezone_errors(request)
    for collection, key in (("messages", "id"), ("triage", "message_id"), ("checks", "message_id"),
                            ("tasks", "id"), ("events", "id"), ("candidates", "candidate_id")):
        ids = [row[key] for row in request.get(collection, [])]
        if len(ids) != len(set(ids)):
            errors.append(f"{collection}: duplicate IDs")
    if role == "ps02":
        messages = {m["id"]: m for m in request["messages"]}
        target_ids = {row["id"] for row in request["tasks"] + request["events"]}
        for row in request["triage"]:
            errors.extend(f"triage/{row['message_id']}: {e}" for e in source_errors(row, messages))
        for row in request["checks"]:
            if row["message_id"] not in messages or (
                row["target_id"] is not None and row["target_id"] not in target_ids
            ):
                errors.append(f"checks/{row['message_id']}: unknown ID")
        for row in request["tasks"]:
            if row["due_date"] is not None and row["due_at"] is not None:
                errors.append(f"tasks/{row['id']}: due XOR")
        for row in request["events"]:
            if not paired_interval(row, "start", "end"):
                errors.append(f"events/{row['id']}: unordered interval")
    return errors


def proposal_errors(row, request, triage, checks, tasks, targets):
    errors = []
    message_id = row["message_id"]
    if triage.get(message_id) != "action_candidate":
        errors.append("missing action_candidate triage")
    if row["due_date"] is not None and row["due_at"] is not None:
        errors.append("due XOR")
    operation = row["operation"]
    if not paired_interval(row, "event_start", "event_end") or (
            operation == "create_event" and row["event_start"] is None):
        errors.append("missing or unordered event interval")
    target = row["target_id"]
    target_version = row["target_version"]
    if target is not None and target not in targets:
        errors.append("unknown target ID")
    if (operation == "update_task" or target_version is not None) and (
            target_version is None or tasks.get(target) != target_version):
        errors.append("update or version requires known task and matching version")
    if request["context"]["coverage"] in {"stale", "unavailable"} and operation not in {
            "clarify", "no_action"}:
        errors.append("operation proposed with insufficient freshness")
    if row["requires_confirmation"] is not True:
        errors.append("confirmation required by PS02 prompt")
    check = checks.get(message_id, {})
    duplicate = check.get("duplicate")
    required_operation = {"exact": "no_action", "possible": "review_duplicate"}.get(duplicate)
    if required_operation and (operation != required_operation or target != check.get("target_id")):
        errors.append("operation or target contradicts duplicate check")
    if row["conflict"] != check.get("conflict", "unknown"):
        errors.append("conflict contradicts runtime check")
    if row["priority"]["U"] is not None and row["priority"]["U"] != check.get("urgency"):
        errors.append("urgency absent from or contradicts runtime check")
    if row["conflict"] == "conflict" and not row["review"]:
        errors.append("conflicting proposal requires review")
    return errors


def reminder_errors(item, candidate, coverage, authorized_channels):
    decision = item["decision"]
    state = candidate["delivery_state"]
    eligibility = candidate["eligibility"]
    errors = []
    if decision == "notify" and (
        state != "pending" or eligibility != "eligible"
        or candidate["channel"] not in authorized_channels or coverage in {"stale", "unavailable"}
    ):
        errors.append("notify requires eligible/pending, fresh input and authorized channel")
    if state in {"delivered", "suppressed"} and decision != "suppress":
        errors.append("delivered or suppressed must remain suppressed")
    if state == "uncertain" and decision != "review":
        errors.append("uncertain must be reviewed")
    if state == "pending":
        if (eligibility == "unknown" or coverage in {"stale", "unavailable"}) and decision != "review":
            errors.append("unknown eligibility or stale input must be reviewed")
        if coverage not in {"stale", "unavailable"}:
            if eligibility in {"quiet", "deferred"} and decision != "defer":
                errors.append("quiet or deferred must be deferred")
            if candidate["critical"] and eligibility == "eligible" and (
                    candidate["channel"] in authorized_channels and decision != "notify"):
                errors.append("eligible critical reminder missed")
    return errors


def response_semantics(role, request, response, authorized_channels):
    errors = timezone_errors(response)
    context = request["context"]
    coverage = context["coverage"]
    if response["run_id"] != context["run_id"]:
        errors.append("run_id mismatch")
    if coverage != "complete" and (response["status"] == "ok" or not response["limitations"]):
        errors.append("incomplete coverage must be reported")
    if role == "ps03":
        candidates = {c["candidate_id"]: c for c in request["candidates"]}
        if Counter(item["candidate_id"] for item in response["items"]) != Counter(candidates.keys()):
            errors.append("must return one item per candidate, with no foreign ID")
        for item in response["items"]:
            key = item["candidate_id"]
            if key in candidates:
                errors.extend(f"{key}: {e}" for e in reminder_errors(
                    item, candidates[key], coverage, authorized_channels))
        return errors
    messages = {m["id"]: m for m in request["messages"]}
    if role == "ps01":
        if Counter(i["message_id"] for i in response["items"]) != Counter(messages.keys()):
            errors.append("must return one classification per message, with no foreign ID")
        for item in response["items"]:
            errors.extend(f"{item['message_id']}: {e}" for e in source_errors(item, messages))
        return errors
    triage = {t["message_id"]: t["kind"] for t in request["triage"]}
    checks = {c["message_id"]: c for c in request["checks"]}
    tasks = {t["id"]: t["version"] for t in request["tasks"]}
    targets = set(tasks) | {e["id"] for e in request["events"]}
    proposals = response["proposals"]
    if any(n > 20 for n in Counter(r["message_id"] for r in proposals).values()):
        errors.append("more than 20 proposals for a single message")
    if len({json.dumps(row, sort_keys=True) for row in proposals}) != len(proposals):
        errors.append("duplicate proposal objects")
    for row in proposals:
        problems = source_errors(row, messages)
        problems += proposal_errors(row, request, triage, checks, tasks, targets)
        errors.extend(f"{row['message_id']}: {problem}" for problem in problems)
    return errors


def expected_comparison(role, case, response):
    expected = case["expected"]
    rows = response["proposals"] if role == "ps02" else response["items"]
    id_field = "candidate_id" if role == "ps03" else "message_id"
    fields = {"routes": "route", "kinds": "kind", "decisions": "decision"}
    comparisons = []

    def record(field, wanted, actual, item=None):
        comparisons.append({"id": item, "field": field, "expected": wanted,
                            "actual": actual, "match": wanted == actual})

    for category, wanted in expected.items():
        if category in fields:
            field = fields[category]
            record(category, wanted, {r[id_field]: r[field] for r in rows})
        elif category == "proposals":
            record("proposal_ids", sorted(wanted), sorted(r[id_field] for r in rows))
            for key, criteria in wanted.items():
                matches = [row for row in rows if row[id_field] == key]
                for field, item in criteria.items():
                    if len(matches) == 1:
                        record(field, item, matches[0][field], key)
                    else:
                        comparisons.append({"id": key, "field": field, "expected": item,
                                            "actual": [row[field] for row in matches], "match": False})
        elif category in {"review", "question", "nullEvidence"}:
            actual = [
                r[id_field] for r in rows if (
                    r["evidence"] is None if category == "nullEvidence" else r[category]
                )
            ]
            record(category, sorted(wanted), sorted(actual))
        elif category == "status":
            record(category, wanted, response["status"])
        else:
            raise ValueError(f"Unrecognized frozen criterion: {category}")
    return comparisons


def negative_checks():
    ps02 = load(AITM / "examples" / "ps02.json")
    ps03 = load(AITM / "examples" / "ps03.json")
    specs = [
        ("due_date_and_due_at", "ps02", ps02, "proposals", {"due_date": "2026-12-04"}, {}),
        ("update_without_target_version", "ps02", ps02, "proposals", {"operation": "update_task"}, {}),
        ("notify_uncertain", "ps03", ps03, "items", {}, {"delivery_state": "uncertain"}),
        ("foreign_message_id", "ps02", ps02, "proposals", {"message_id": "outside-batch"}, {}),
        ("fabricated_evidence", "ps02", ps02, "proposals", {"evidence": "Срок отсутствует."}, {}),
        ("notify_unauthorized", "ps03", ps03, "items", {}, {"channel": "unapproved"}),
        ("confirmation_false_no_action", "ps02", ps02, "proposals",
         {"operation": "no_action", "requires_confirmation": False}, {}),
        ("a01_score", "ps02", ps02, "proposals",
         {"priority": {**ps02["expected_response"]["proposals"][0]["priority"], "score": 80}}, {}),
    ]
    checks = []
    for name, role, fixture, collection, change, candidate_change in specs:
        request, response = deepcopy(fixture["request"]), deepcopy(fixture["expected_response"])
        assert not schema_errors(role, "request", request)
        assert not schema_errors(role, "response", response)
        assert not request_semantics(role, request)
        assert not response_semantics(role, request, response, {"owner_private"})
        if candidate_change:
            request["candidates"][0].update(candidate_change)
        response[collection][0].update(change)
        request_schema = schema_errors(role, "request", request)
        structural = schema_errors(role, "response", response)
        semantic = None if structural or request_schema else response_semantics(
            role, request, response, {"owner_private"})
        checks.append({"id": name, "response_mutation": change, "request_mutation": candidate_change,
                       "request_schema_errors": request_schema, "response_schema_errors": structural,
                       "harness_semantic_errors": semantic,
                       "blocked_by_harness": bool(request_schema or structural or semantic)})
    return checks


def representation_checks():
    results = []
    fixture = load(AITM / "examples" / "ps02.json")
    request, response = fixture["request"], fixture["expected_response"]
    second_sentence = "Подтвердите получение."
    request["messages"][0]["body"] += " " + second_sentence
    second = deepcopy(response["proposals"][0])
    second.update(title="Подтвердить получение", evidence=second_sentence,
                  due_date=None, due_at=None, due_tz=None)
    response["proposals"].append(second)
    results.append({
        "id": "D02_two_actions_same_message",
        "example": {"message_id": second["message_id"], "added_body_sentence": second_sentence,
                    "added_proposal": second},
        "request_schema_errors": schema_errors("ps02", "request", request),
        "response_schema_errors": schema_errors("ps02", "response", response),
        "harness_semantic_errors": response_semantics("ps02", request, response, set()),
    })
    fixture = load(AITM / "examples" / "ps01.json")
    request, response = fixture["request"], fixture["expected_response"]
    notice = "Аварийная сигнализация. Ответ не требуется."
    request["messages"][0].update(subject="Аварийная сигнализация", body=notice)
    response["items"][0].update(kind="reference", route="P0", evidence=notice,
                                summary="Зафиксирована аварийная сигнализация.",
                                rationale="Критическое сообщение без запроса действия.")
    results.append({
        "id": "D05_critical_reference_without_task",
        "example": {"body": notice, "item": response["items"][0]},
        "request_schema_errors": schema_errors("ps01", "request", request),
        "response_schema_errors": schema_errors("ps01", "response", response),
        "harness_semantic_errors": response_semantics("ps01", request, response, set()),
    })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blocked-reason", required=True,
                        help="Reason assigned to cases missing a worker result")
    args = parser.parse_args()
    assert FORMAT.conforms("2026-12-04T16:00:00+03:00", "date-time")
    assert not FORMAT.conforms("2026-12-04T16:00:00", "date-time")
    assert not FORMAT.conforms("2026-02-30", "date")
    assert ZoneInfo("Europe/Moscow").key == "Europe/Moscow"
    hashes, cases = verify_baseline()
    results = []
    for case in cases:
        case_id, role, request = case["id"], case["role"], case["request"]
        directory = HERE / "cases" / case_id
        save(directory / "input.json", {"role": role, "request": request})
        structural = schema_errors(role, "request", request)
        semantic = None if structural else request_semantics(role, request)
        raw = directory / "response.raw.json"
        result = {
            "id": case_id, "role": role, "status": "BLOCKED", "request_schema_errors": structural,
            "request_semantic_errors": semantic, "response_schema_errors": None,
            "response_semantic_errors": None, "expected_comparison": None,
            "reason": args.blocked_reason, "repair": "NOT RUN",
        }
        capture = directory / "capture.json"
        if capture.is_file():
            metadata = load(capture)
            result["worker"] = metadata
            if metadata.get("blocked_reason"):
                result["reason"] = metadata["blocked_reason"]
        if raw.is_file() and capture.is_file() and not metadata.get("blocked_reason"):
            result.update(evaluate_response(case, raw))
        save(directory / "result.json", result)
        results.append(result)
    negatives = negative_checks()
    save(HERE / "CHECK_RESULTS.json", {
        "validator": {"jsonschema": version("jsonschema"), "tzdata": version("tzdata"),
                      "draft": "2020-12", "format_checker": True},
        "hashes": hashes, "scenarios": results, "negative_checks": negatives,
        "representation_checks": representation_checks(),
    })
    if not all(check["blocked_by_harness"] for check in negatives):
        raise SystemExit("One or more negative checks were not rejected")


def evaluate_response(case, raw):
    try:
        response = load(raw)
    except (ValueError, UnicodeError):
        return {"status": "FAIL", "reason": "Primary model output is not JSON"}
    role = case["role"]
    structural = schema_errors(role, "response", response)
    if structural:
        return {"status": "FAIL", "reason": "Primary schema validation failed",
                "response_schema_errors": structural}
    semantic = response_semantics(role, case["request"], response, {"owner_private"})
    comparisons = expected_comparison(role, case, response)
    reason = None
    if semantic:
        reason = "Primary response violates contract checks"
    elif not all(c["match"] for c in comparisons):
        reason = "Primary response differs from frozen expected values"
    return {"status": "FAIL" if reason else "PASS",
            "reason": reason, "response_schema_errors": structural,
            "response_semantic_errors": semantic, "expected_comparison": comparisons}


if __name__ == "__main__":
    main()

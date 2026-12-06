"""Single-process, fixture-only PAIM-P01 coordinator."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

PILOT = Path(__file__).resolve().parents[1]
DOCS = PILOT.parents[1]
EVIDENCE = PILOT / "evidence"
AITM = DOCS / "aitm/versions/v0.1.2"
sys.path.insert(0, str(AITM))

from runtime.planning import finalize
from runtime.scheduler import alerts_from_triage
from runtime.validation import evidence_span, freshness, instant, require, validate_response, zone

ACCOUNT, OWNER, CHANNEL = "synthetic-a", "synthetic-owner", "local-stub"
CORPUS = "OWNER_DECISION.md"
CORPUS_SHA = "7c2365c88e6623ea152f5db7683cd908bfa0d109d6e3f92bdfda6150cf3e9470"


def load(name):
    return json.loads((EVIDENCE / name).read_bytes())


def digest(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def lock_external():
    """Use the historical replay's audit-hook approach, denying socket creation too."""
    blocked = []

    def deny(event, args):
        if event.startswith(("socket.", "subprocess.", "os.spawn", "os.exec", "ctypes.")) or event in {
            "os.system", "os.startfile", "os.posix_spawn", "os.fork", "os.forkpty", "os.kill"
        }:
            blocked.append(event)
            raise PermissionError("External capability disabled for P01: " + event)

    sys.addaudithook(deny)
    return blocked


def scope_rows(data):
    require(data["scope"] == {"owner": OWNER, "account": ACCOUNT, "channel": CHANNEL}, "scope denied")
    batches, excluded, seen = [], Counter(), {}
    for batch in data["batches"]:
        allowed = []
        for row in batch:
            ident, source, revision, subject, body = row
            meta = data["metadata_overrides"].get(ident, {})
            if (meta.get("owner", OWNER), meta.get("account", ACCOUNT)) != (OWNER, ACCOUNT):
                excluded["scope_denied"] += 1
                continue
            key = source, revision
            if key in seen:
                require(seen[key] == (subject, body), "inconsistent duplicate revision")
                excluded["exact_duplicates"] += 1
                continue
            seen[key] = subject, body
            granted = data["sources"].get(source)
            if granted is None:
                excluded["revoked"] += 1
                continue
            if revision < granted[0]:
                excluded["superseded"] += 1
                continue
            require(granted == [revision, ident], "unverified source version")
            allowed.append({
                "id": ident, "source_id": source, "provider": "synthetic", "account_ref": ACCOUNT,
                "subject": subject, "body": body, "received_at": data["now"],
                "observed_at": data["now"], "freshness_status": "fresh", "truncated": False,
                "source_timezone": meta.get("timezone", data["timezone"]),
                "authorization_status": "authorized",
            })
        batches.append(allowed)
    present = {row["source_id"] for batch in batches for row in batch}
    missing = set(data["sources"]) - present
    if missing:
        excluded["missing_current"] = len(missing)
    return batches, dict(excluded)


def project_source(name, version, owner, granted):
    require(name == CORPUS and owner == OWNER and granted and version == CORPUS_SHA,
            "project corpus scope or version denied")
    require(digest(PILOT / CORPUS) == CORPUS_SHA, "project source changed")
    return {"document": name, "sha256": version, "section": "Гейты"}


def context(data, run_id, coverage="complete"):
    return {"run_id": run_id, "now": data["now"], "timezone": data["timezone"],
            "coverage": coverage, "ttl_seconds": 86400, "policy": "PAIM-P01 synthetic analysis"}


def envelope(ctx, **payload):
    complete = ctx["coverage"] == "complete"
    return {"run_id": ctx["run_id"], "status": "ok" if complete else "partial",
            "limitations": [] if complete else ["Неполный снимок источника"], **payload}


def mock_triage(request, mock):
    items = []
    for message in request["messages"]:
        ident = message["id"]
        route, kind, summary, *quote = mock["triage"][ident]
        items.append({
            "message_id": ident, "source_id": message["source_id"], "kind": kind, "route": route,
            "summary": summary, "evidence": quote[0] if quote else message["body"] or None,
            "rationale": "Ручная фикстура ответа PS01",
            "review": route == "unknown" or ident == "m13",
            "question": "Уточнить исходные сведения?" if route == "unknown" else None,
        })
    return envelope(request["context"], items=items)


def mock_extract(request, mock):
    actions = []
    for message in request["messages"]:
        ident = message["id"]
        for title, quote, commitment, deadline, *ends in mock["actions"].get(ident, []):
            exact = deadline if deadline and "T" in deadline and not ends else None
            actions.append({
                "message_id": ident, "source_id": message["source_id"], "title": title,
                "kind": "event" if ends else "task", "evidence": quote, "commitment": commitment,
                "assignee": None, "due_date": deadline if deadline and "T" not in deadline else None,
                "due_at": exact, "due_tz": message["source_timezone"] if exact else None,
                "event_start": deadline if ends else None, "event_end": ends[0] if ends else None,
                "question": {"m13": "Макет получен?", "m16": "Какой часовой пояс?"}.get(ident),
            })
    return envelope(request["context"], actions=actions)


def action_time(row):
    return row["due_date"] or row["due_at"] or row["event_start"]


def matching_tasks(data, row):
    return [task for task in data["tasks"] if task["owner"] == OWNER
            and task["source_id"] == row["source_id"] and task["title"] == row["title"]]


def overlaps(data, row):
    if not row["event_start"]:
        return []
    return [event for event in data["calendar"]
            if event["owner"] == OWNER and event["status"] == "confirmed"
            and instant(event["start"]) < instant(row["event_end"])
            and instant(row["event_start"]) < instant(event["end"])]


def guard_action(data, request, row, message, checks):
    ctx = request["context"]
    ident = message["id"]
    key = [ident, row["evidence"], row["title"], row["kind"], row["commitment"],
           action_time(row), row["event_end"]]
    binding = checks.get("bindings", {}).get(ident)
    reason = None
    if ctx["coverage"] != "complete" or message["truncated"]:
        reason = "неполный охват"
    elif checks.get("status") != "observed" or not checks.get("observed_at"):
        reason = "backend-проверка отсутствует или неопределённа"
    elif freshness(checks["observed_at"], ctx) != "fresh":
        reason = "backend-проверка устарела или имеет неизвестное время"
    elif binding != [OWNER, ACCOUNT, message["source_id"], *data["sources"].get(message["source_id"], [])]:
        reason = "владелец или версия проверки не совпадают"
    elif checks["actions"].count(key) > 1:
        reason = "неоднозначная backend-проверка"
    elif ident in checks["review"]:
        reason = checks["review"][ident]
    elif key not in checks["actions"] or row["assignee"] is not None:
        reason = "смысл действия, обязательства или срока не подтверждён"
    elif row["due_at"] and row["due_tz"] != message["source_timezone"]:
        reason = "часовой пояс срока не подтверждён"
    elif row["question"]:
        reason = "требуется уточнение"
    if reason:
        # Unsupported model fields are withheld from owner output.
        return {"message": ident, "disposition": "review", "reason": reason}
    tasks, events = matching_tasks(data, row), overlaps(data, row)
    visible = [target for kind in ("tasks", "calendar") for target in data[kind]
               if target["owner"] == OWNER]
    detail = {"message": ident, "source": row["source_id"], "revision": binding[3],
              **{k: row[k] for k in ("kind", "title", "commitment", "due_at", "due_date",
                                    "due_tz", "event_start", "event_end", "evidence")}}
    if {target["id"]: target["version"] for target in visible} != checks.get("snapshots"):
        return {"message": ident, "disposition": "review",
                "reason": "неполный снимок или версия цели не совпадает"}
    if len(tasks) > 1:
        reason = "неоднозначная цель Tasks"
    elif tasks and (tasks[0]["status"] != "open" or tasks[0]["due_date"] != row["due_date"]):
        reason = "состояние или дата Tasks расходятся с письмом"
    elif events:
        reason = "интервал пересекается со снимком Calendar"
    elif row["due_at"]:
        reason = "точный срок требует проверки, поле Tasks хранит только дату"
    detail["references"] = tasks + events
    detail["disposition"] = "review" if reason else "duplicate" if tasks else "proposal"
    detail["reason"] = reason
    return detail


def worker_response(role, request, mock, responses):
    if responses is None:
        return {"ps01": mock_triage, "ps02": mock_extract}[role](request, mock)
    captured = responses[request["context"]["run_id"]][role]
    require(captured["status"] == "ok" and captured["request"] == request,
            "captured worker used different input or did not complete")
    return captured["response"]


def analyze(data, mock, checks, *, coverage="complete", fault=None, responses=None):
    batches, excluded = scope_rows(data)
    incomplete = fault or excluded.get("revoked") or excluded.get("missing_current")
    result = {"coverage": "partial" if incomplete else coverage,
              "fault": fault, "excluded": excluded, "triage": [], "actions": [],
              "alerts": [], "backlog": [], "workers": [], "candidate_reviews": []}
    coverage = result["coverage"]
    for number, messages in enumerate(batches, 1):
        if fault:
            result["backlog"].extend({"message": m["id"], "reason": fault} for m in messages)
            continue
        if not messages:
            continue
        ctx = context(data, f"p01-batch-{number}", coverage)
        request = {"context": ctx, "messages": messages}
        triage = worker_response("ps01", request, mock, responses)
        validate_response("ps01", request, triage)
        result["workers"].append({"role": "PS01", "request": request, "response": triage})
        source_rows = {m["id"]: m for m in messages}
        candidates = []
        for item in triage["items"]:
            ident = item["message_id"]
            source = source_rows[ident]
            expected_alert = checks["p0"].get(ident)
            signal = expected_alert or item["route"] == "P0"
            alert_ok = (signal and coverage == "complete" and expected_alert is not None
                        and item["route"] == "P0"
                        and checks.get("status") == "observed"
                        and checks.get("observed_at") is not None
                        and freshness(checks["observed_at"], ctx) == "fresh"
                        and checks.get("bindings", {}).get(ident)
                        == [OWNER, ACCOUNT, source["source_id"], *data["sources"][source["source_id"]]]
                        and expected_alert == item["summary"] == item["evidence"]
                        and evidence_span(source["body"], expected_alert) is not None)
            if alert_ok:
                scoped_request = {**request, "messages": [source]}
                scoped_response = {**triage, "items": [item]}
                alerts, _ = alerts_from_triage(scoped_request, scoped_response)
                require(len(alerts) == 1, "verified alert rejected by AITM")
                result["alerts"].append({**alerts[0], "revision": data["sources"][source["source_id"]][0]})
            if item["review"] or signal and not alert_ok or coverage != "complete":
                reason = "проверить возможный P0" if signal else "проверить классификацию или охват"
                result["backlog"].append({"message": ident, "reason": reason})
            route = "unknown" if signal and not alert_ok else item["route"]
            result["triage"].append({"message": ident, "source": source["source_id"],
                                     "revision": data["sources"][source["source_id"]][0],
                                     "route": route})
            if item["kind"] == "action_candidate":
                candidates.append(source)
        if not candidates:
            continue
        request = {"context": ctx, "messages": candidates}
        extraction = worker_response("ps02", request, mock, responses)
        final = finalize(request, extraction, {"targets": [], "checks": []})
        result["workers"].append({"role": "PS02", "request": request, "response": extraction,
                                  "identity_reviews": final["identity_reviews"]})
        for ident in final["identity_reviews"]:
            result["backlog"].append({"message": ident, "reason": "неоднозначная цитата AITM"})
        represented = {r["message_id"] for r in extraction["actions"]}
        result["backlog"].extend({"message": m["id"], "reason": "PS02 не выделил действие"}
                                 for m in candidates if m["id"] not in represented)
        for action in final["proposals"]:
            message = source_rows[action["message_id"]]
            checked = guard_action(data, request, action, message, checks)
            result["actions"].append(checked)
            if checked["disposition"] == "review":
                result["candidate_reviews"].append(checked["message"])
    return result


def fixture():
    frozen = load("freeze.json")
    for name, expected in frozen["sha256"].items():
        require(digest(EVIDENCE / name) == expected, "frozen input changed: " + name)
    data, mock, checks = (load(name) for name in ("inputs.json", "mock.json", "semantic_checks.json"))
    for event in data["calendar"]:
        zone(event["timezone"])
        require(instant(event["start"]) < instant(event["end"]), "invalid fixture calendar interval")
    checks["status"] = "observed"
    checks["bindings"] = {
        ident: [OWNER, ACCOUNT, source, rev, ident] for source, (rev, ident) in data["sources"].items()
    }
    return data, mock, checks

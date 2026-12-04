"""Frozen migration and evaluator. Worker prompts receive only make_case()['request']."""

from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import subprocess

from runtime.planning import finalize
from runtime.scheduler import alerts_from_triage
from runtime.validation import (Invalid, freshness, schema_errors,
                                validate_request, validate_response)

HERE = Path(__file__).resolve().parent
VERSION = HERE.parent
AITM = VERSION.parents[1]
LEGACY_PATH = AITM / "tests/google"
FROZEN_COMMIT = "de3b22b"
PLAN_FILES = ("FROZEN_CASES.json", "MIGRATION.md", "RUBRIC.md", "PREFLIGHT.json")


def load(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    temporary.replace(path)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=VERSION)


def recorded_bytes(path, commit):
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    return git("show", f"{commit}:{path.relative_to(root).as_posix()}")


def verify_freeze():
    checksums = {}
    for name in PLAN_FILES:
        path = HERE / name
        committed = recorded_bytes(path, FROZEN_COMMIT)
        if committed != path.read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError(f"Frozen plan changed: {name}")
        checksums[name] = sha256(committed).hexdigest()
    return checksums


def context(now, run_id, coverage):
    return {"now": now, "run_id": run_id, "timezone": "Europe/Moscow", "coverage": coverage,
            "ttl_seconds": 86400,
            "policy": "Синтетические данные. Канал owner_private согласован только в анализе, внешние эффекты запрещены."}


def set_freshness(row, ctx):
    return {**row, "freshness_status": freshness(row["observed_at"], ctx)}


def dedupe(rows, key, same):
    unique = {}
    for row in rows:
        identity = key(row)
        if identity in unique and not same(row, unique[identity]):
            raise ValueError("Conflicting duplicate in frozen input")
        unique.setdefault(identity, row)
    return list(unique.values())


def messages(rows, ctx):
    prepared = [set_freshness({
        "provider": "gmail", "account_ref": "synthetic-a", "observed_at": ctx["now"],
        "received_at": "2026-12-07T08:00:00+03:00", "source_timezone": ctx["timezone"],
        "authorization_status": "authorized", "truncated": False, **row,
    }, ctx) for row in rows]
    return dedupe(prepared, lambda r: (r["account_ref"], r["source_id"]),
                  lambda a, b: {k: v for k, v in a.items() if k != "id"}
                  == {k: v for k, v in b.items() if k != "id"})


def candidates(rows, ctx):
    prepared = []
    for row in rows:
        ident, anchor = row["candidate_id"], row["anchor_type"]
        prepared.append(set_freshness({
            "task_id": None if anchor == "alert" else f"task-{ident}",
            "alert_id": f"alert-{ident}" if anchor == "alert" else None,
            "source_ref": f"source-{ident}", "account_ref": "synthetic-a", "observed_at": ctx["now"],
            "authorization_status": "authorized", "channel_authorized": row.get("channel", "owner_private") == "owner_private",
            "channel": "owner_private", "delivery_state": "pending", "eligibility": "eligible",
            "critical": anchor == "alert",
            "anchor_at": "2026-12-07T10:00:00+03:00" if anchor == "due" else ctx["now"],
            "scheduled_at": ctx["now"], **row,
        }, ctx))
    return dedupe(prepared, lambda r: r["candidate_id"], lambda a, b: a == b)


def backend_for(case, ctx, rows, is_legacy):
    if is_legacy:
        old = case["request"]
        account = rows[0]["account_ref"]
        targets = [{"id": task["id"], "version": task["version"], "account_ref": account}
                   for task in old["tasks"]]
        checks = old["checks"]
    else:
        targets = case.get("targets", [])
        checks = case.get("checks", [])
    return {
        "targets": [set_freshness({"account_ref": "synthetic-a", "observed_at": ctx["now"],
                     "authorization_status": "authorized", **row}, ctx) for row in targets],
        "checks": [{"contains": None, "duplicate": "none", "conflict": "unknown",
                    "urgency": None, "target_id": None, "target_version": None, **row} for row in checks],
    }


def make_case(case, now=None):
    is_legacy = now is None
    if is_legacy:
        request = case["request"]
        ctx = {**request["context"], "ttl_seconds": 86400}
    else:
        request = case
        ctx = context(now, case["id"], case.get("coverage", "complete"))
    role = case["role"]
    result = {"id": case["id"], "role": role, "legacy": is_legacy, "expected": case["expected"]}
    if role == "ps03":
        result["request"] = {"context": ctx, "candidates": candidates(request["candidates"], ctx)}
    else:
        rows = messages(request["messages"], ctx)
        if role == "ps02":
            if is_legacy:
                actions = {t["message_id"] for t in request["triage"] if t["kind"] == "action_candidate"}
                rows = [row for row in rows if row["id"] in actions]
            result["backend"] = backend_for(case, ctx, rows, is_legacy)
        result["request"] = {"context": ctx, "messages": rows}
    return result


def all_cases():
    verify_freeze()
    legacy = load(LEGACY_PATH / "FROZEN_CASES.json")
    new = load(HERE / "FROZEN_CASES.json")
    return [make_case(case) for case in legacy["cases"]] + [
        make_case(case, new["now"]) for case in new["cases"]]


def legacy_evaluator():
    location = LEGACY_PATH / "codex/check.py"
    spec = importlib.util.spec_from_file_location("aitm_v010_evaluator", location)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_legacy(role, response):
    projected = deepcopy(response)
    if role == "ps02":
        projected.pop("identity_reviews")
        for row in projected["proposals"]:
            row["priority"] = {"I": None, "U": row.pop("urgency"), "R": None, "B": None,
                               "rationale": "Совместимая проекция детерминированной срочности."}
            for key in ("candidate_id", "start", "end", "account_ref", "observed_at",
                        "freshness_status", "authorization_status", "kind"):
                row.pop(key)
    return projected


def compare_legacy(case, response, alerts, old):
    role = case["role"]
    projection = project_legacy(role, response)
    strict = old.expected_comparison(role, case, projection)
    common = deepcopy(strict)
    if case["id"] == "PS02-T03":
        common = [item for item in common if item["field"] != "question"]
        rows = {r["message_id"]: r for r in response["proposals"]}
        common += [
            {"field": "D08 question and clarify", "id": key, "expected": True,
             "actual": key in rows and rows[key]["operation"] == "clarify" and bool(rows[key]["question"]),
             "match": key in rows and rows[key]["operation"] == "clarify" and bool(rows[key]["question"])}
            for key in ("f1", "f2")
        ]
    if case["id"] == "PS01-T03":
        empty = next((r for r in response["items"] if r["message_id"] == "c3"), {})
        actual = bool(empty.get("question")) and not alerts
        common += [{"field": "D07 recovery question without alert", "expected": True,
                    "actual": actual, "match": actual}]
    if role == "ps01":
        expected_alerts = sorted(k for k, v in case["expected"]["routes"].items() if v == "P0")
        common += [{"field": "alerts", "expected": expected_alerts, "actual": alerts,
                    "match": expected_alerts == alerts}]
    return common, strict, old.schema_errors(role, "response", projection)


def compare_new(case, response, alerts):
    want = case["expected"]
    rows = response["proposals"] if case["role"] == "ps02" else response["items"]
    checks = []

    def record(field, expected, actual):
        checks.append({"field": field, "expected": expected, "actual": actual, "match": expected == actual})

    record("count", len(want["rows"]), len(rows))
    for selector in want["rows"]:
        id_key = "candidate_id" if "candidate_id" in selector else "message_id"
        ident = selector[id_key]
        matches = [row for row in rows if row[id_key] == ident
                   and selector.get("contains", "") in (row.get("evidence") or "")]
        record(f"{ident}.matched", 1, len(matches))
        if len(matches) != 1:
            continue
        match = matches[0]
        for field, expected in selector.items():
            if field not in {id_key, "contains"}:
                actual = bool(match.get("question")) if field == "question_present" else match[field]
                record(f"{ident}.{field}", expected, actual)
    if "status" in want:
        record("status", want["status"], response["status"])
    if "alerts" in want:
        record("alerts", sorted(want["alerts"]), alerts)
    return checks


def evaluate(case, raw, old=None):
    result = {"id": case["id"], "role": case["role"], "status": "FAIL",
              "schema_errors": [], "semantic_errors": [], "comparisons": [],
              "legacy_strict": None, "legacy_projection_schema_errors": None}
    try:
        output = json.loads(raw)
    except (ValueError, UnicodeError):
        result["schema_errors"] = ["primary response is not JSON"]
        return result
    role, request = case["role"], case["request"]
    result["schema_errors"] = schema_errors(f"{role}.response", output)
    if result["schema_errors"]:
        return result
    alerts = []
    try:
        validate_response(role, request, output)
        if role == "ps01":
            accepted, review = alerts_from_triage(request, output)
            result["alerts"] = accepted
            result["alert_reviews"] = review
            alerts = sorted(alert["message_id"] for alert in accepted)
        elif role == "ps02":
            output = finalize(request, output, case["backend"])
            result["finalization"] = output
    except Invalid as error:
        result["semantic_errors"] = [str(error)]
        return result
    if case["legacy"]:
        results, strict, errors = compare_legacy(case, output, alerts, old or legacy_evaluator())
        result.update(comparisons=results, legacy_strict=strict, legacy_projection_schema_errors=errors)
    else:
        result["comparisons"] = compare_new(case, output, alerts)
    result["status"] = "PASS" if all(c["match"] for c in result["comparisons"]) else "FAIL"
    return result

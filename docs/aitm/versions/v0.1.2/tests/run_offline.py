"""Run the frozen local test plan and publish reproducible synthetic evidence."""

import ast
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import io
from pathlib import Path
import sys
from time import perf_counter
import unittest

from runtime.reminders import build_reminders
from tests.cases import HERE, PRIOR_TESTS, fixture, load, prior, save, standard_input
from tests.test_reminders import negative_controls, run_scheduler_scenario

FREEZE_COMMIT = "bfeeff28376877d4bfea89119e199f7146fd1723"
VERSION = HERE.parent
PRIOR = PRIOR_TESTS.parent
OUT = HERE / "actual"


def verify_inputs():
    frozen = {}
    for name in prior.PLAN_FILES:
        path = HERE / name
        committed = prior.recorded_bytes(path, FREEZE_COMMIT)
        if path.read_bytes().replace(b"\r\n", b"\n") != committed:
            raise ValueError(f"Changed frozen input: {name}")
        frozen[name] = sha256(committed).hexdigest()
    root = Path(prior.git("rev-parse", "--show-toplevel").decode().strip())
    report = load(HERE / "PREFLIGHT.json")
    for name, digest in report["baseline_git_sha256"].items():
        working = (root / name).read_bytes()
        if digest not in (sha256(working).hexdigest(), sha256(working.replace(b"\r\n", b"\n")).hexdigest()):
            raise ValueError(f"Changed historical artifact: {name}")
    inherited = [path for name in ("prompts", "schemas", "examples")
                 for path in (PRIOR / name).iterdir() if not path.name.lower().startswith("ps03")
                 and not path.name.startswith("PS-03")]
    inherited += [PRIOR / "runtime/planning.py", PRIOR / "MCP_INTEGRATION.md"]
    for path in inherited:
        target = VERSION / path.relative_to(PRIOR)
        if path.read_bytes().replace(b"\r\n", b"\n") != target.read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError(f"Changed shared artifact: {path.name}")
    modified = {"reminder_decision", "validate_response"}
    before, after = [ast.parse((version / "runtime/validation.py").read_text(encoding="utf-8"))
                     for version in (PRIOR, VERSION)]
    def unchanged(tree):
        return {node.name: ast.dump(node) for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name not in modified}

    if unchanged(before) != unchanged(after):
        raise ValueError("Changed shared validator function")
    return frozen, len(report["baseline_git_sha256"]), len(inherited)


def offline_replay(case, old):
    ident = case["id"]
    old_input = load(fixture(ident, "input.json"))
    # The recorded model input excludes the backend checks reconstructed by the frozen plan.
    projected_input = {key: case[key] for key in ("role", "request")}
    raw = fixture(ident, "response.raw.json").read_bytes()
    saved_result = load(fixture(ident, "result.json"))
    result = prior.evaluate(case, raw, old)
    matching = all(saved_result.get(key) == value for key, value in result.items())
    return {
        "id": ident, "role": case["role"],
        "status": "PASS" if (result["status"] == "PASS" and matching and
                             old_input == projected_input) else "FAIL",
        "preserved_result": matching, "preserved_input": old_input == projected_input,
        "response_sha256": sha256(raw).hexdigest(),
        "replayed_result": result,
    }


def run_standard(entry, previous, old):
    ident = entry["id"]
    request, scope = standard_input(entry)
    started = perf_counter()
    machine, presentation = build_reminders(request, **scope)
    render_seconds = perf_counter() - started
    save(OUT / ident / "machine.json", machine)
    save(OUT / ident / "presentation.json", presentation)
    expected_matches = presentation == entry["expected_presentation"]
    comparisons = []
    negative = None
    scheduler = None
    case = previous.get(ident)
    if case and case["legacy"]:
        projection = {**presentation, "items": [{k: v for k, v in row.items() if k != "critical"}
                                                 for row in presentation["items"]]}
        comparisons, _, _ = prior.compare_legacy(case, projection, [], old)
    elif case:
        comparisons = prior.compare_new(case, presentation, [])

    guards_preserved = True
    if case:
        historical = load(fixture(ident, "response.raw.json"))
        guards_preserved = (historical["status"] == machine["status"] and
                            {x["candidate_id"]: x["decision"] for x in historical["items"]} ==
                            {x["candidate_id"]: x["decision"] for x in machine["items"]})
    negative_ok = scheduler_ok = True
    if "rejected_mutations" in entry:
        harness = unittest.TestCase()
        negative = negative_controls(harness, request, scope)
        negative_ok = negative == sorted(entry["rejected_mutations"])
    if "expected_scheduler" in entry:
        scheduler = run_scheduler_scenario(request)
        scheduler_ok = scheduler == entry["expected_scheduler"]
    passed = (expected_matches and all(x["match"] for x in comparisons) and guards_preserved
              and negative_ok and scheduler_ok)
    return {
        "id": ident, "status": "PASS" if passed else "FAIL",
        "canonical_presentation": expected_matches, "historical_comparisons": comparisons,
        "historical_decisions_and_coverage_preserved": guards_preserved if case else None,
        "negative_controls_rejected": negative, "simulated_scheduler": scheduler,
        "render_seconds": round(render_seconds, 6),
    }


def run_units():
    groups = {}
    for name in ("test_runtime", "test_reminders"):
        stream = io.StringIO()
        suite = unittest.defaultTestLoader.loadTestsFromName(f"tests.{name}")
        started = perf_counter()
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        print(stream.getvalue(), end="")
        groups[name] = {"count": result.testsRun, "passed": result.wasSuccessful(),
                        "elapsed_seconds": round(perf_counter() - started, 6)}
    return groups


def verify_examples():
    for role in ("ps01", "ps02", "ps03"):
        example = load(VERSION / f"examples/{role}.json")
        if role == "ps03":
            request = example["request"]
            actual = build_reminders(request, account_ref=example["account_ref"])
            if actual != (example["machine"], example["presentation"]):
                raise ValueError("PS03 example mismatch")
        else:
            from runtime.validation import validate_response

            validate_response(role, example["request"], example["response"])


def main():
    start = datetime.now(timezone.utc)
    clock = perf_counter()
    frozen, protected, inherited = verify_inputs()
    implementation = prior.git("rev-parse", "HEAD").decode().strip()
    plan = load(HERE / "FROZEN_CASES.json")
    previous = {case["id"]: case for case in prior.all_cases()}
    old = prior.legacy_evaluator()
    denied_external = []

    def deny_external(event, args):
        if event in {"subprocess.Popen", "os.system", "os.spawn", "socket.connect", "socket.getaddrinfo"}:
            denied_external.append(event)
            raise RuntimeError(f"External operation in offline run: {event}")

    sys.addaudithook(deny_external)
    units = run_units()
    verify_examples()
    offline = [offline_replay(previous[row["id"]], old) for row in plan["offline"]]
    standard = [run_standard(entry, previous, old) for entry in plan["standard"]]
    for row in offline + standard:
        save(OUT / row["id"] / "result.json", row)
        print(row["id"], row["status"])
    passed = (units["test_runtime"]["passed"] and units["test_runtime"]["count"] == 24
              and units["test_reminders"]["passed"] and units["test_reminders"]["count"] >= 12
              and len(offline) == 12 and len(standard) == 9 and not denied_external
              and all(row["status"] == "PASS" for row in offline + standard))
    save(HERE / "CHECK_RESULTS.json", {
        "status": "PASS" if passed else "FAIL", "units": units,
        "offline_ps01_ps02": [{"id": row["id"], "status": row["status"]} for row in offline],
        "standard_ps03": standard, "optional_model_selector": "NOT RUN",
    })
    save(HERE / "RUN_MANIFEST.json", {
        "command_from_v0.1.2": "python -B -m tests.run_offline",
        "started_utc": start.isoformat(), "ended_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(perf_counter() - clock, 6),
        "python_version": sys.version.split()[0],
        "dependencies": {"jsonschema": version("jsonschema"), "tzdata": version("tzdata")},
        "implementation_head_at_run": implementation,
        "freeze_commit": FREEZE_COMMIT, "frozen_sha256": frozen,
        "protected_historical_files": protected, "unchanged_inherited_files": inherited,
        "worker_invocations": 0, "worker_tokens": {"input": 0, "cached_input": 0, "output": 0},
        "external_operations_blocked": denied_external,
        "coordinator_usage": None, "subscription_limit_snapshots": None,
        "examples_checked": ["ps01", "ps02", "ps03"],
    })
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

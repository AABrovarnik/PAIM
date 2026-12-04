"""Load frozen v0.1.2 cases and the historical offline evaluator."""

import importlib.util
from pathlib import Path

from runtime.reminders import CheckFact, migrate_legacy_request

HERE = Path(__file__).resolve().parent
PRIOR_TESTS = HERE.parent.parent / "v0.1.1/tests"
spec = importlib.util.spec_from_file_location("aitm_v011_cases", PRIOR_TESTS / "cases.py")
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)

load, save = prior.load, prior.save
candidates, context, messages = prior.candidates, prior.context, prior.messages


def fixture(ident, name):
    return PRIOR_TESTS / "actual" / ident / name


def standard_case(ident):
    return next(case for case in load(HERE / "FROZEN_CASES.json")["standard"] if case["id"] == ident)


def standard_input(case):
    if "legacy_input" in case:
        request = migrate_legacy_request(load(fixture(case["legacy_input"], "input.json"))["request"])
    else:
        request = case["request"]
    rows = request["candidates"]
    approved = case["display_titles"]
    scope = {
        "account_ref": rows[0]["account_ref"],
        "trusted_facts": [CheckFact(**row) for row in case.get("trusted_facts", [])],
        "display_titles": {(row["account_ref"], row["source_ref"], row["candidate_id"]):
                           approved[row["candidate_id"]]
                           for row in rows if row["candidate_id"] in approved},
    }
    return request, scope

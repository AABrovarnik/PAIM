"""Grounding, deterministic decisions and simulated transport regressions."""

from copy import deepcopy
from dataclasses import replace
from datetime import time, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from runtime.reminders import build_reminders, validate_machine, validate_presentation
from runtime.scheduler import Reminder, Scheduler, alerts_from_triage, degraded_coverage
from runtime.validation import Invalid, instant
from tests.cases import standard_case, standard_input
from tests.test_runtime import triage


def run_scheduler_scenario(request):
    now = instant(request["context"]["now"])
    account = "synthetic-a"
    channel = "owner_private"
    options = {"quiet": (time(8), time(9, 5))}
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "outbox.db"
        scheduler = Scheduler(path, lambda: now, **options)
        registrations = []
        try:
            scheduler.set_channel(account, channel, True)
            for anchor in ("due", "check", "review"):
                registrations.append(scheduler.register(Reminder(
                    account, "local", anchor, anchor, now.isoformat(), channel, "<script>не выводить</script>")))
            quiet_enqueue = scheduler.enqueue_due()
        finally:
            scheduler.close()
        now += timedelta(minutes=8)
        scheduler = Scheduler(path, lambda: now, **options)
        try:
            due_enqueue = scheduler.enqueue_due()
            by_reminder = {row["reminder_id"]: row["body"] for row in scheduler.outbox()}
            bodies = [by_reminder[ident] for ident in registrations if ident in by_reminder]
            scheduler.simulate_dispatch(lambda *_: "delivered")
            scheduler._claim()
        finally:
            scheduler.close()
        scheduler = Scheduler(path, lambda: now, **options)
        try:
            recovered = scheduler.recover_interrupted()
            repeat_enqueue = scheduler.enqueue_due()
            states = sorted(row["state"] for row in scheduler.outbox())
        finally:
            scheduler.close()
    return dict(quiet_enqueue=quiet_enqueue, due_enqueue=due_enqueue, repeat_enqueue=repeat_enqueue,
                bodies=bodies, recovered=recovered, states=states,
                coverage=degraded_coverage(False)["coverage"], model_calls=0)


def negative_controls(test, request, scope):
    """Run frozen G02 mutations, each against an otherwise valid control."""
    machine, presentation = build_reminders(request, **scope)
    machine_scope = {k: v for k, v in scope.items() if k != "display_titles"}
    validate_machine(request, machine, **machine_scope)
    validate_presentation(request, machine, presentation, **scope)
    rejected = []

    def rejects(name, check):
        with test.subTest(mutation=name):
            with test.assertRaises(Invalid):
                check()
            rejected.append(name)

    forged = deepcopy(request)
    candidate = forged["candidates"][0]
    candidate["check_type"] = "await_response"
    rejects("unproven_type", lambda: build_reminders(forged, **scope))
    candidate["evidence_ref"] = dict(account_ref=candidate["account_ref"],
                                    source_ref=candidate["source_ref"], fact_id="fabricated")
    rejects("fake_fact", lambda: build_reminders(forged, **scope))
    positive, positive_scope = standard_input(standard_case("G01"))
    fact = positive_scope["trusted_facts"][0]
    for field, other in [("account_ref", "synthetic-b"), ("source_ref", "foreign-source"),
                         ("candidate_id", "other-candidate"), ("check_type", "status_check")]:
        foreign = {**positive_scope, "trusted_facts": [replace(fact, **{field: other}),
                                                      *positive_scope["trusted_facts"][1:]]}
        rejects("foreign_fact", lambda: build_reminders(positive, **foreign))
    mixed = deepcopy(request)
    mixed["candidates"][1]["account_ref"] = "synthetic-b"
    rejects("foreign_account", lambda: build_reminders(mixed, **scope))

    for name, field, value in [
        ("free_text", "prose", "Произвольный текст модели."),
        ("unknown_code", "reason_code", "fabricated"),
        ("false_delivery", "reason_code", "delivered"),
        ("false_date", "parameters", {"due_at": "2026-12-25T09:00:00+03:00", "timezone": "Europe/Moscow"}),
    ]:
        mutated = deepcopy(machine)
        mutated["items"][0][field] = value
        rejects(name, lambda: validate_machine(request, mutated, **machine_scope))
    for field in ("text", "rationale", "digest", "limitations"):
        mutated = deepcopy(presentation)
        invented = "Договор подписан; оплата просрочена."
        if field in ("text", "rationale"):
            mutated["items"][0][field] = invented
        else:
            mutated[field] = [invented]
        rejects("false_status", lambda: validate_presentation(request, machine, mutated, **scope))
    for name, ids in [("unknown_id", ["foreign"]), ("duplicate_id", ["hostile", "hostile"])]:
        rejects(name, lambda: validate_machine(request, {**machine, "digest_ids": ids}, **machine_scope))
    return sorted(set(rejected))


class GroundedReminders(unittest.TestCase):
    def evaluate(self, ident):
        request, scope = standard_input(standard_case(ident))
        return build_reminders(request, **scope)

    def test_n08_all_presentation_fields_match_grounded_expected(self):
        machine, result = self.evaluate("N08")
        self.assertEqual(result, standard_case("N08")["expected_presentation"])
        self.assertEqual(machine["items"][1]["reason_code"], "freshness_stale")

    def test_unknown_neutral_despite_response_wording_in_title(self):
        machine, result = self.evaluate("N09")
        self.assertEqual(machine["items"][0]["template_id"], "check")
        self.assertEqual(result["items"][0], standard_case("N09")["expected_presentation"]["items"][0])

    def test_typed_await_response_is_a_question_based_on_verified_fact(self):
        machine, result = self.evaluate("G01")
        self.assertEqual(machine["items"][0]["template_id"], "await_response")
        self.assertEqual(result["items"][0]["text"], "Проверить, поступил ли ответ.")

    def test_all_typed_controls_match_canonical_output(self):
        machine, result = self.evaluate("G01")
        self.assertEqual([row["template_id"] for row in machine["items"]],
                         ["await_response", "measurement_check", "status_check", "payment_check", "check"])
        self.assertEqual(result, standard_case("G01")["expected_presentation"])

    def test_forgery_injection_and_scope_negative_controls(self):
        case = standard_case("G02")
        request, scope = standard_input(case)
        self.assertEqual(negative_controls(self, request, scope), sorted(case["rejected_mutations"]))

    def test_hostile_stale_and_revoked_exact_presentation(self):
        machine, result = self.evaluate("G02")
        self.assertEqual(result, standard_case("G02")["expected_presentation"])
        self.assertEqual([item["reason_code"] for item in machine["items"]],
                         ["ready", "freshness_stale", "restricted"])

    def test_even_approved_hostile_title_is_rejected_as_display(self):
        case = standard_case("G02")
        case["display_titles"]["hostile"] = case["request"]["candidates"][0]["title"]
        request, scope = standard_input(case)
        self.assertEqual(build_reminders(request, **scope)[1], case["expected_presentation"])

    def test_foreign_display_title_is_ignored(self):
        request, scope = standard_input(standard_case("G01"))
        scope["display_titles"] = {("synthetic-b", "source-generic", "generic"): "Контроль заявки"}
        self.assertEqual(build_reminders(request, **scope)[1]["items"][-1]["text"], "Контрольная проверка.")

    def test_allowed_digest_ids_and_critical_visible_outside_digest(self):
        request, scope = standard_input(standard_case("G03"))
        alert = request["candidates"][3]
        request["candidates"] += [{**alert, "candidate_id": f"extra-{i}", "alert_id": f"extra-alert-{i}"}
                                  for i in range(3)]
        machine, presentation = build_reminders(request, **scope)
        self.assertEqual(machine["digest_ids"], ["alert", "extra-0", "extra-1"])
        self.assertEqual([item["candidate_id"] for item in presentation["items"] if item["critical"]],
                         ["alert", "extra-0", "extra-1", "extra-2"])

    def test_duplicate_candidate_identity_rejected(self):
        request, scope = standard_input(standard_case("G01"))
        request["candidates"].append(deepcopy(request["candidates"][0]))
        with self.assertRaisesRegex(Invalid, "duplicate"):
            build_reminders(request, **scope)

    def test_future_observation_is_not_fresh(self):
        request, scope = standard_input(standard_case("G03"))
        row = request["candidates"][0]
        row["observed_at"] = "2026-12-07T09:05:00+03:00"
        with self.assertRaisesRegex(Invalid, "freshness"):
            build_reminders(request, **scope)
        row["freshness_status"] = "unknown"
        machine, presentation = build_reminders(request, **scope)
        self.assertEqual(machine["items"][0]["reason_code"], "freshness_unknown")
        self.assertIsNone(presentation["items"][0]["text"])

    def test_due_comparison_uses_exact_trusted_instants(self):
        machine, result = self.evaluate("PS03-T01")
        self.assertEqual([item["template_id"] for item in machine["items"]], ["due", "due_elapsed"])
        self.assertEqual(result, standard_case("PS03-T01")["expected_presentation"])
        request, scope = standard_input(standard_case("G03"))
        request["candidates"][0]["anchor_at"] = "2026-02-30T10:00:00+03:00"
        with self.assertRaises(Invalid):
            build_reminders(request, **scope)

    def test_fixed_clock_replay_and_no_worker_or_network(self):
        with patch("subprocess.Popen", side_effect=AssertionError("worker invoked")), patch(
                "socket.create_connection", side_effect=AssertionError("network invoked")):
            self.assertEqual(self.evaluate("G03"), self.evaluate("G03"))
            self.assertEqual(self.evaluate("G03")[1], standard_case("G03")["expected_presentation"])

    def test_scheduler_restart_and_outage(self):
        case = standard_case("G03")
        with patch("subprocess.Popen", side_effect=AssertionError("worker invoked")), patch(
                "socket.create_connection", side_effect=AssertionError("network invoked")):
            self.assertEqual(run_scheduler_scenario(case["request"]), case["expected_scheduler"])

    def test_legacy_queued_body_regenerated_before_stub_dispatch(self):
        now = instant("2026-12-07T09:00:00+03:00")
        scheduler = Scheduler(":memory:", lambda: now)
        self.addCleanup(scheduler.close)
        scheduler.set_channel("synthetic-a", "owner_private", True)
        scheduler.register(Reminder("synthetic-a", "local", "r", "check", now.isoformat(),
                                    "owner_private", "private"))
        self.assertEqual(scheduler.enqueue_due(), 1)
        scheduler.db.execute("UPDATE outbox SET body='legacy body with private data'")
        emitted = []
        self.assertEqual(scheduler.simulate_dispatch(
            lambda _, __, body: emitted.append(body) or "delivered"), "delivered")
        self.assertEqual(emitted, ["Контрольная проверка."])

    def test_stale_critical_proof_cannot_dispatch(self):
        request, response = triage()
        now = instant(request["context"]["now"])
        scheduler = Scheduler(":memory:", lambda: now)
        self.addCleanup(scheduler.close)
        alerts, _ = alerts_from_triage(request, response)
        scheduler.set_channel("synthetic-a", "owner_private", True)
        scheduler.set_source("synthetic-a", alerts[0]["source_ref"], True)
        self.assertEqual(scheduler.register_alerts(request, response, "owner_private")[0],
                         [alerts[0]["alert_id"]])
        self.assertEqual(scheduler.enqueue_due(), 1)
        now += timedelta(days=2)
        self.assertIsNone(scheduler.simulate_dispatch(lambda *_: self.fail("stale alert dispatched")))

"""Deterministic assertions against the executable reference runtime."""

from copy import deepcopy
from datetime import timedelta, time
from pathlib import Path
import sqlite3
import tempfile
import unittest

from runtime.planning import DecisionLedger, approve_exact, finalize, validate_final, verify_approval
from runtime.reminders import build_reminders, migrate_legacy_request
from runtime.scheduler import Reminder, Scheduler, alerts_from_triage, degraded_coverage
from runtime.validation import Invalid, a01_score, instant, schema_errors, validate_request, validate_response
from tests.cases import candidates, context, messages


NOW = "2026-11-25T09:00:00+03:00"
LATER = "2026-11-25T09:08:00+03:00"
A = "Проверьте насос."
B = "Отправьте акт."
C = "Подтверждено затопление. Ответ не требуется."


def plan(body=A, two=False):
    ctx = context(NOW, "unit-ps02", "complete")
    request = {"context": ctx, "messages": messages([
        {"id": "m", "source_id": "s", "body": body, "subject": "Работы", "received_at": NOW}], ctx)}
    action = {"message_id": "m", "source_id": "s", "evidence": A, "kind": "task",
              "title": "Проверить насос", "assignee": None, "commitment": "requested",
              "due_date": None, "due_at": None, "due_tz": None,
              "event_start": None, "event_end": None, "question": None}
    output = {"run_id": ctx["run_id"], "status": "ok", "limitations": [], "actions": [action]}
    if two:
        output["actions"].append(dict(action, evidence=B, title="Отправить акт"))
    backend = {"checks": [], "targets": []}
    return request, output, backend


def remind(**overrides):
    ctx = context(NOW, "unit-ps03", "complete")
    data = {"candidate_id": "r", "title": "Акт", "anchor_type": "check", **overrides}
    request = migrate_legacy_request({"context": ctx, "candidates": candidates([data], ctx)})
    output, _ = build_reminders(request, account_ref="synthetic-a")
    return request, output


def triage(kind="reference", **overrides):
    ctx = context(NOW, "unit-ps01", "complete")
    request = {"context": ctx, "messages": messages([
        {"id": "m", "source_id": "s", "body": C, "subject": "Авария", "received_at": NOW,
         **overrides}], ctx)}
    output = {"run_id": ctx["run_id"], "status": "ok", "limitations": [],
              "items": [{"message_id": "m", "source_id": "s", "kind": kind, "route": "P0",
                         "summary": "Затопление", "evidence": C, "rationale": "Подтверждённая угроза.",
                         "review": True, "question": None}]}
    return request, output


class Validation(unittest.TestCase):
    def test_due_xor(self):
        request, extraction, _ = plan()
        extraction["actions"][0].update(due_date="2026-11-25", due_at=NOW)
        with self.assertRaises(Invalid):
            validate_response("ps02", request, extraction)

    def test_update_requires_target_and_version(self):
        request, extraction, backend = plan()
        final = finalize(request, extraction, backend)
        final["proposals"][0]["operation"] = "update_task"
        with self.assertRaises(Invalid):
            validate_final(request, extraction, backend, final)

    def test_uncertain_notification_rejected(self):
        request, output = remind(delivery_state="uncertain")
        unsafe = deepcopy(output)
        unsafe["items"][0].update(decision="notify", reason_code="ready", template_id="check")
        with self.assertRaisesRegex(Invalid, "unsafe"):
            validate_response("ps03", request, unsafe, account_ref="synthetic-a")
        self.assertEqual(output["items"][0]["decision"], "review")
        validate_response("ps03", request, output, account_ref="synthetic-a")

    def test_foreign_id_rejected(self):
        request, extraction, _ = plan()
        extraction["actions"][0]["message_id"] = "foreign"
        with self.assertRaisesRegex(Invalid, "foreign"):
            validate_response("ps02", request, extraction)

    def test_fabricated_evidence_rejected(self):
        request, extraction, _ = plan()
        extraction["actions"][0]["evidence"] = "Выполнено."
        with self.assertRaisesRegex(Invalid, "fabricated"):
            validate_response("ps02", request, extraction)

    def test_unauthorized_channel(self):
        request, output = remind(channel="other", channel_authorized=False)
        output["items"][0].update(decision="notify", reason_code="ready", template_id="check")
        with self.assertRaisesRegex(Invalid, "unsafe"):
            validate_response("ps03", request, output, account_ref="synthetic-a")

    def test_invalid_formats_and_timezone(self):
        request, extraction, _ = plan()
        bad_date = deepcopy(extraction)
        bad_date["actions"][0]["due_date"] = "2026-02-30"
        with self.assertRaises(Invalid):
            validate_response("ps02", request, bad_date)
        with self.assertRaises(Invalid):
            validate_response("ps02", request, {**extraction, "actions": [
                {**extraction["actions"][0], "due_at": "2026-11-25T09:00:00"}]})
        request["context"]["timezone"] = "Invalid/Zone"
        with self.assertRaisesRegex(Invalid, "IANA"):
            validate_request("ps02", request)

    def test_interval_order(self):
        request, extraction, _ = plan()
        extraction["actions"][0].update(kind="event", event_start=LATER, event_end=NOW)
        with self.assertRaisesRegex(Invalid, "interval"):
            validate_response("ps02", request, extraction)

    def test_a01_contract(self):
        self.assertEqual(a01_score({"I": 8, "R": 9, "B": 7}, 5), 73)
        self.assertIsNone(a01_score({"I": 8, "R": 9, "B": 7}, None))
        self.assertEqual(a01_score({"I": None}, None, manual=64), 64)
        with self.assertRaises(Invalid):
            a01_score({"I": 8, "score": 73}, 5)
        request, extraction, _ = plan()
        extraction["actions"][0]["score"] = 73
        self.assertTrue(schema_errors("ps02.response", extraction))
        with self.assertRaises(Invalid):
            validate_response("ps02", request, extraction)

    def test_partial_coverage_and_empty_review(self):
        request, output = triage(body="")
        request["context"]["coverage"] = "partial"
        output["items"][0].update(kind="unknown", route="unknown", evidence=None, question="Где текст?")
        with self.assertRaisesRegex(Invalid, "coverage"):
            validate_response("ps01", request, output)
        output.update(status="partial", limitations=["Обрезан источник."])
        validate_response("ps01", request, output)
        output["items"][0]["review"] = False
        with self.assertRaises(Invalid):
            validate_response("ps01", request, output)


class Planning(unittest.TestCase):
    def test_false_confirmation_blocked_and_exact_approval(self):
        request, extraction, backend = plan()
        final = finalize(request, extraction, backend)
        row = final["proposals"][0]
        approval = approve_exact(request, extraction, backend, final, row["candidate_id"],
                                 "owner", "tasks", LATER)
        self.assertTrue(verify_approval(approval, "owner", "tasks", None, True, NOW, row))
        with self.assertRaisesRegex(Invalid, "payload changed"):
            verify_approval(approval, "owner", "tasks", None, True, NOW, dict(row, title="Другая задача"))
        with self.assertRaises(Invalid):
            verify_approval(approval, "owner", "tasks", None, False, NOW, row)
        with self.assertRaisesRegex(Invalid, "stale"):
            verify_approval(approval, "owner", "tasks", None, True, "2026-11-25T09:05:00+03:00",
                            row, ttl_seconds=240)
        row["requires_confirmation"] = False
        with self.assertRaises(Invalid):
            validate_final(request, extraction, backend, final)

    def test_no_action_false_control(self):
        request, extraction, backend = plan()
        backend["targets"] = [{"id": "t", "account_ref": "synthetic-a", "version": "1",
                               "freshness_status": "fresh", "authorization_status": "authorized"}]
        backend["checks"] = [{"message_id": "m", "contains": None, "duplicate": "exact", "target_id": "t"}]
        final = finalize(request, extraction, backend)
        row = final["proposals"][0]
        self.assertEqual((row["operation"], row["requires_confirmation"]), ("no_action", False))
        validate_final(request, extraction, backend, final)
        with self.assertRaises(Invalid):
            approve_exact(request, extraction, backend, final, row["candidate_id"], "owner", "tasks", LATER)

    def test_distinct_actions_replay_and_duplicate_id(self):
        request, extraction, backend = plan(f"{A} {B}", two=True)
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / "decisions.db"
            for _ in range(2):
                with sqlite3.connect(database) as conn:
                    records = DecisionLedger(conn)
                    final = finalize(request, extraction, backend, records)
                    ids = [r["candidate_id"] for r in final["proposals"]]
                    self.assertEqual(len(set(ids)), 2)
                    self.assertEqual(set(ids), {r[0] for r in conn.execute("SELECT id FROM candidate_decision")})
                conn.close()
        final["proposals"].append(deepcopy(final["proposals"][0]))
        with self.assertRaisesRegex(Invalid, "duplicate"):
            validate_final(request, extraction, backend, final)

    def test_forged_offsets_and_incomplete_outputs(self):
        request, extraction, backend = plan(f"{A} {B}", two=True)
        final = finalize(request, extraction, backend)
        final["proposals"][0]["start"] = 3
        with self.assertRaisesRegex(Invalid, "offsets"):
            validate_final(request, extraction, backend, final)
        final = finalize(request, extraction, backend)
        final["proposals"].pop()
        with self.assertRaisesRegex(Invalid, "incomplete"):
            validate_final(request, extraction, backend, final)

    def test_ambiguous_evidence_goes_to_review(self):
        request, extraction, backend = plan(f"{A} {A}")
        final = finalize(request, extraction, backend)
        self.assertEqual((final["status"], final["proposals"], final["identity_reviews"]), ("partial", [], ["m"]))

    def test_21_actions_truncate(self):
        phrases = [f"Проверьте насос №{n}." for n in range(21)]
        request, extraction, backend = plan(" ".join(phrases))
        original = extraction["actions"][0]
        extraction["actions"] = [dict(original, evidence=phrase) for phrase in phrases]
        final = finalize(request, extraction, backend)
        self.assertEqual((final["status"], len(final["proposals"]), final["identity_reviews"]),
                         ("partial", 20, ["m"]))

    def test_stale_and_foreign_target_no_write(self):
        request, extraction, backend = plan()
        backend["checks"] = [{"message_id": "m", "contains": None, "target_id": "t",
                              "target_version": "1"}]
        target = {"id": "t", "account_ref": "other", "version": "1", "freshness_status": "fresh",
                  "authorization_status": "authorized"}
        backend["targets"] = [target]
        result = finalize(request, extraction, backend)
        self.assertEqual(result["proposals"][0]["operation"], "clarify")
        target.update(account_ref="synthetic-a", freshness_status="stale")
        result = finalize(request, extraction, backend)
        self.assertEqual(result["proposals"][0]["operation"], "clarify")
        target["freshness_status"] = "fresh"
        result = finalize(request, extraction, backend)
        self.assertEqual(result["proposals"][0]["operation"], "update_task")
        result["proposals"][0]["target_version"] = "0"
        with self.assertRaisesRegex(Invalid, "altered"):
            validate_final(request, extraction, backend, result)


class Scheduling(unittest.TestCase):
    def setUp(self):
        self.current = instant(NOW)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "scheduler.db"
        self.scheduler = self.open()
        self.scheduler.set_channel("synthetic-a", "owner_private", True)

    def open(self, **options):
        scheduler = Scheduler(self.database, lambda: self.current, **options)
        self.addCleanup(scheduler.close)
        return scheduler

    def ordinary(self, anchor="due", time_at=NOW, critical=False):
        return Reminder("synthetic-a", "local", "r", anchor, time_at, "owner_private", "Акт", critical)

    def test_restart_due_check_review_and_fallback(self):
        for anchor in ("due", "check", "review"):
            self.scheduler.register(self.ordinary(anchor, LATER))
        self.assertEqual(self.scheduler.enqueue_due(), 0)
        self.current += timedelta(minutes=8)
        restarted = self.open()
        self.assertTrue(degraded_coverage(False)["manual_review"])
        self.assertEqual(restarted.enqueue_due(), 3)
        for anchor in ("due", "check", "review"):
            restarted.register(self.ordinary(anchor, LATER))
        self.assertEqual(restarted.enqueue_due(), 0)
        self.assertEqual(len(restarted.outbox()), 3)
        self.assertTrue(all(r["state"] == "queued" for r in restarted.outbox()))

    def test_critical_reference_and_action_alert_without_task(self):
        for kind in ("reference", "action_candidate"):
            request, output = triage(kind)
            alerts, _ = alerts_from_triage(request, output)
            self.assertNotIn("task_id", alerts[0])
            self.scheduler.set_source("synthetic-a", alerts[0]["source_ref"], True)
            ids, review = self.scheduler.register_alerts(request, output, "owner_private")
            self.assertEqual(ids, [alerts[0]["alert_id"]])
            self.assertEqual(review, [])
            candidates = list(self.scheduler.alert_candidates(request["context"], "synthetic-a"))
            validate_request("ps03", {"context": request["context"], "candidates": candidates})
            self.assertEqual((len(candidates), candidates[0]["task_id"]), (1, None))
            self.assertEqual(list(self.scheduler.alert_candidates(request["context"], "foreign")), [])
        self.assertEqual(self.scheduler.enqueue_due(), 1)
        self.assertEqual(self.scheduler.enqueue_due(), 0)

    def test_invalid_alert_proof_and_unauthorized_source(self):
        request, output = triage(authorization_status="revoked")
        self.assertEqual(self.scheduler.register_alerts(request, output, "owner_private"), ([], ["m"]))
        request, output = triage()
        self.assertEqual(self.scheduler.register_alerts(request, output, "owner_private"), ([], ["m"]))
        output["items"][0]["evidence"] = "Чужое доказательство."
        with self.assertRaisesRegex(Invalid, "fabricated"):
            self.scheduler.register_alerts(request, output, "owner_private")
        self.assertEqual(self.scheduler.enqueue_due(), 0)

    def test_quiet_policy(self):
        scheduler = self.open(quiet=(time(8), time(10)))
        scheduler.register(self.ordinary(critical=True))
        scheduler.register(self.ordinary("check"))
        self.assertEqual(scheduler.enqueue_due(), 0)
        bypass = self.open(quiet=(time(8), time(10)), critical_bypass=True)
        self.assertEqual(bypass.enqueue_due(), 1)
        self.current += timedelta(hours=1)
        self.assertEqual(scheduler.enqueue_due(), 1)

    def test_revocation_before_enqueue_and_dispatch_and_account_isolation(self):
        self.scheduler.register(self.ordinary())
        self.scheduler.set_channel("synthetic-a", "owner_private", False)
        self.assertEqual(self.scheduler.enqueue_due(), 0)
        self.scheduler.set_channel("synthetic-a", "owner_private", True)
        self.assertEqual(self.scheduler.enqueue_due(), 1)
        self.scheduler.set_channel("synthetic-a", "owner_private", False)
        self.scheduler.set_channel("synthetic-b", "owner_private", True)
        self.assertIsNone(self.scheduler.simulate_dispatch(lambda *_: self.fail("revoked dispatch")))
        self.assertEqual(self.scheduler.outbox()[0]["state"], "cancelled")

    def test_uncertain_and_interrupted_no_blind_resend(self):
        self.scheduler.register(self.ordinary())
        self.scheduler.register(self.ordinary("check"))
        self.assertEqual(self.scheduler.enqueue_due(), 2)
        self.assertEqual(self.scheduler.simulate_dispatch(lambda *_: "uncertain"), "uncertain")
        self.assertIsNotNone(self.scheduler._claim())
        restarted = self.open()
        self.assertEqual(restarted.recover_interrupted(), 1)
        self.assertEqual(restarted.enqueue_due(), 0)
        self.assertIsNone(restarted.simulate_dispatch(lambda *_: self.fail("blind resend")))
        self.assertEqual([r["state"] for r in restarted.outbox()], ["uncertain", "uncertain"])

    def test_simulated_delivery_is_distinct_from_enqueue(self):
        self.scheduler.register(self.ordinary())
        self.assertEqual(self.scheduler.enqueue_due(), 1)
        self.assertEqual(self.scheduler.outbox()[0]["state"], "queued")
        self.assertEqual(self.scheduler.simulate_dispatch(lambda *_: "delivered"), "delivered")
        self.assertIsNone(self.scheduler.simulate_dispatch(lambda *_: self.fail("second dispatch")))


if __name__ == "__main__":
    unittest.main()

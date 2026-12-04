"""SQLite reference scheduler. Time and transport are always injected by local tests."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timezone
import json
import sqlite3

from .reminders import build_reminders
from .validation import (canonical, evidence_span, freshness, instant, require, stable_id, structure,
                         validate_response, zone)


@dataclass(frozen=True)
class Reminder:
    account_ref: str
    source_ref: str
    reminder_id: str
    anchor_type: str
    scheduled_at: str
    channel: str
    title: str
    critical: bool = False


SCHEMA = """
CREATE TABLE IF NOT EXISTS channel_grant (
    account TEXT, channel TEXT, allowed INTEGER NOT NULL,
    PRIMARY KEY (account, channel)
);
CREATE TABLE IF NOT EXISTS source_grant (
    account TEXT, source_ref TEXT, allowed INTEGER NOT NULL,
    PRIMARY KEY (account, source_ref)
);
CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY, account TEXT NOT NULL, source_ref TEXT NOT NULL, anchor TEXT NOT NULL,
    scheduled TEXT NOT NULL, channel TEXT NOT NULL, title TEXT NOT NULL, critical INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS critical_alert (
    id TEXT PRIMARY KEY, reminder_id TEXT NOT NULL REFERENCES reminders(id), proof TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
    id TEXT PRIMARY KEY, reminder_id TEXT NOT NULL REFERENCES reminders(id),
    scheduled TEXT NOT NULL, channel TEXT NOT NULL, body TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('queued','dispatching','delivered','uncertain','cancelled')),
    UNIQUE (reminder_id, scheduled, channel)
);
"""


def degraded_coverage(model_available):
    if model_available:
        return {"coverage": "complete", "manual_review": False}
    return {"coverage": "partial", "manual_review": True,
            "reason": "Unclassified critical sources may be missed during model outage"}


def alerts_from_triage(request, response):
    validate_response("ps01", request, response)
    messages = {row["id"]: row for row in request["messages"]}
    alerts, review = [], []
    for row in response["items"]:
        if row["route"] != "P0":
            continue
        source = messages[row["message_id"]]
        span = evidence_span(source["body"], row["evidence"])
        if (request["context"]["coverage"] in {"stale", "unavailable"}
                or source["authorization_status"] != "authorized" or source["freshness_status"] != "fresh"
                or source["truncated"] or span is None):
            review.append(source["id"])
            continue
        account_ref, source_id = source["account_ref"], source["source_id"]
        alert = {
            "alert_id": stable_id("alert", account_ref, source_id), "account_ref": account_ref,
            "source_id": source_id, "source_ref": stable_id("source", account_ref, source_id),
            "message_id": source["id"], "evidence": row["evidence"], "start": span[0], "end": span[1],
            "priority": "P0", "observed_at": source["observed_at"], "state": "pending",
            "title": row["summary"],
        }
        structure("critical_alert", alert)
        alerts.append(alert)
    return alerts, review


class Scheduler:
    def __init__(self, database, clock, timezone_name="Europe/Moscow", quiet=None, critical_bypass=False):
        self.db = sqlite3.connect(database, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self.clock = clock
        self.tz = zone(timezone_name)
        self.quiet = quiet
        self.critical_bypass = critical_bypass

    def close(self):
        self.db.close()

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.rollback()
            raise
        else:
            self.db.commit()

    def set_channel(self, account, channel, allowed):
        self.db.execute("INSERT OR REPLACE INTO channel_grant VALUES (?, ?, ?)",
                        (account, channel, bool(allowed)))

    def set_source(self, account, source_ref, allowed):
        self.db.execute("INSERT OR REPLACE INTO source_grant VALUES (?, ?, ?)",
                        (account, source_ref, bool(allowed)))

    def _permitted(self, account, source_ref, channel, anchor):
        grant = self.db.execute(
            "SELECT allowed FROM channel_grant WHERE account=? AND channel=?",
            (account, channel)).fetchone()
        source = self.db.execute(
            "SELECT allowed FROM source_grant WHERE account=? AND source_ref=?",
            (account, source_ref)).fetchone()
        return bool(grant and grant["allowed"] and (
            source["allowed"] if source is not None else anchor != "alert"
        ))

    def _quiet_now(self, now, critical):
        if self.quiet is None or critical and self.critical_bypass:
            return False
        start, end = self.quiet
        local = now.astimezone(self.tz).time()
        if start < end:
            return start <= local < end
        return local >= start or local < end if start > end else False

    def _store(self, reminder):
        instant_scheduled = instant(reminder.scheduled_at).isoformat()
        key = stable_id("reminder", reminder.account_ref, reminder.source_ref,
                        reminder.reminder_id, reminder.anchor_type, instant_scheduled, reminder.channel)
        self.db.execute("INSERT OR IGNORE INTO reminders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
            key, reminder.account_ref, reminder.source_ref, reminder.anchor_type, instant_scheduled,
            reminder.channel, reminder.title, reminder.critical,
        ))
        return key

    def register(self, reminder):
        require(reminder.anchor_type in {"due", "check", "review"}, "invalid ordinary anchor")
        require(all((reminder.account_ref, reminder.source_ref, reminder.reminder_id,
                     reminder.channel, reminder.title)), "missing reminder identity")
        with self.transaction():
            require(self._permitted(reminder.account_ref, reminder.source_ref, reminder.channel,
                                    reminder.anchor_type), "registration not authorized")
            return self._store(reminder)

    def register_alerts(self, request, response, channel):
        alerts, review = alerts_from_triage(request, response)
        accepted = []
        with self.transaction():
            for alert in alerts:
                if not self._permitted(alert["account_ref"], alert["source_ref"], channel, "alert"):
                    review.append(alert["message_id"])
                    continue
                existing = self.db.execute("SELECT 1 FROM critical_alert WHERE id=?",
                                           (alert["alert_id"],)).fetchone()
                if existing is None:
                    reminder = self._store(Reminder(alert["account_ref"], alert["source_ref"],
                        alert["alert_id"], "alert", request["context"]["now"], channel, alert["title"], True))
                    self.db.execute("INSERT INTO critical_alert VALUES (?, ?, ?)",
                                    (alert["alert_id"], reminder, canonical(alert)))
                accepted.append(alert["alert_id"])
        return accepted, review

    def alert_candidates(self, context, account_ref):
        now = instant(context["now"])
        rows = self.db.execute(
            """SELECT a.proof, r.*, o.state
               FROM critical_alert a JOIN reminders r ON a.reminder_id=r.id
               LEFT JOIN outbox o ON o.reminder_id=r.id WHERE r.account=? ORDER BY a.id""",
            (account_ref,),
        )
        for row in rows:
            alert = json.loads(row["proof"])
            permitted = self._permitted(row["account"], row["source_ref"], row["channel"], "alert")
            state = {"delivered": "delivered", "uncertain": "uncertain", "dispatching": "uncertain",
                     "cancelled": "suppressed"}.get(row["state"], "pending")
            yield {"candidate_id": alert["alert_id"], "task_id": None, "alert_id": alert["alert_id"],
                   "source_ref": alert["source_ref"], "title": row["title"], "anchor_type": "alert",
                   "check_type": None, "evidence_ref": None,
                   "anchor_at": alert["observed_at"], "scheduled_at": row["scheduled"],
                   "eligibility": "quiet" if self._quiet_now(now, True) else "eligible",
                   "delivery_state": state, "critical": True, "channel": row["channel"],
                   "channel_authorized": permitted, "account_ref": row["account"],
                   "observed_at": alert["observed_at"],
                   "freshness_status": freshness(alert["observed_at"], context),
                   "authorization_status": "authorized" if permitted else "revoked"}

    def _render_pending(self, row, ident, now, permitted):
        context = {"run_id": ident, "now": now.isoformat(), "timezone": self.tz.key,
                   "coverage": "complete", "ttl_seconds": 86400, "policy": "local-scheduler"}
        proof = json.loads(row["proof"]) if row["proof"] is not None else None
        # Ordinary registrations are local records. Only alert proofs carry an external observation.
        observed_at = context["now"] if proof is None else proof["observed_at"]
        candidate = {
            "candidate_id": ident, "task_id": ident if proof is None else None,
            "alert_id": None if proof is None else proof["alert_id"],
            "account_ref": row["account"], "source_ref": row["source_ref"],
            "title": row["title"], "anchor_type": row["anchor"], "anchor_at": None,
            "check_type": "unknown" if row["anchor"] == "check" else None, "evidence_ref": None,
            "scheduled_at": row["scheduled"],
            "eligibility": "quiet" if self._quiet_now(now, row["critical"]) else "eligible",
            "delivery_state": "pending", "critical": bool(row["critical"]),
            "channel": row["channel"], "channel_authorized": permitted,
            "observed_at": observed_at, "freshness_status": freshness(observed_at, context),
            "authorization_status": "authorized" if permitted else "revoked",
        }
        _, presentation = build_reminders({"context": context, "candidates": [candidate]},
                                          account_ref=row["account"])
        return presentation["items"][0]

    def enqueue_due(self):
        now = self.clock().astimezone(timezone.utc)
        count = 0
        with self.transaction():
            due = self.db.execute(
                """SELECT r.*, a.proof FROM reminders AS r
                   LEFT JOIN critical_alert a ON a.reminder_id=r.id WHERE r.scheduled <= ?
                   AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.reminder_id=r.id)
                   ORDER BY r.scheduled, r.id""", (now.isoformat(),)).fetchall()
            for row in due:
                permitted = self._permitted(row["account"], row["source_ref"], row["channel"], row["anchor"])
                item = self._render_pending(row, row["id"], now, permitted)
                if item["decision"] != "notify":
                    continue
                key = stable_id("outbox", row["id"], row["scheduled"], row["channel"])
                inserted = self.db.execute("INSERT OR IGNORE INTO outbox VALUES (?, ?, ?, ?, ?, 'queued')",
                    (key, row["id"], row["scheduled"], row["channel"], item["text"]))
                count += inserted.rowcount
        return count

    def _claim(self):
        now = self.clock().astimezone(timezone.utc)
        with self.transaction():
            rows = self.db.execute(
                """SELECT o.*, r.account, r.source_ref, r.anchor, r.critical, r.title, a.proof
                   FROM outbox o JOIN reminders r ON o.reminder_id=r.id
                   LEFT JOIN critical_alert a ON a.reminder_id=r.id
                   WHERE o.state='queued' ORDER BY o.scheduled, o.id"""
            ).fetchall()
            for row in rows:
                permitted = self._permitted(row["account"], row["source_ref"], row["channel"], row["anchor"])
                if not permitted:
                    self.db.execute("UPDATE outbox SET state='cancelled' WHERE id=?", (row["id"],))
                    continue
                item = self._render_pending(row, row["reminder_id"], now, permitted)
                if item["decision"] == "notify":
                    self.db.execute("UPDATE outbox SET state='dispatching', body=? WHERE id=?",
                                    (item["text"], row["id"]))
                    return {name: item["text"] if name == "body" else row[name]
                            for name in row.keys() if name not in {"title", "proof"}}
        return None

    def simulate_dispatch(self, transport):
        job = self._claim()
        if job is None:
            return None
        try:
            outcome = transport(job["id"], job["channel"], job["body"])
        except Exception:
            outcome = "uncertain"
        state = "delivered" if outcome == "delivered" else "uncertain"
        self.db.execute("UPDATE outbox SET state=? WHERE id=? AND state='dispatching'", (state, job["id"]))
        return state

    def recover_interrupted(self):
        """Use at restart when the prior simulated dispatcher is no longer active."""
        with self.transaction():
            return self.db.execute("UPDATE outbox SET state='uncertain' WHERE state='dispatching'").rowcount

    def outbox(self):
        return [dict(row) for row in self.db.execute("SELECT * FROM outbox ORDER BY scheduled, id")]

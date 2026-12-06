"""Fixture grant checks around the existing single AITM queue and PS03 renderer."""

from pilot import ACCOUNT, CHANNEL, OWNER, context
from runtime.reminders import build_reminders
from runtime.scheduler import Reminder
from runtime.validation import freshness, require, stable_id


def approved(data, confirmation, ctx):
    same_task = [task for task in data["tasks"] if task["id"] == confirmation["task_id"]
                 and task["owner"] == OWNER]
    source = data["sources"].get(confirmation["source_id"])
    return bool(
        data["scope"] == {"owner": OWNER, "account": ACCOUNT, "channel": CHANNEL}
        and confirmation["state"] == "active" and confirmation["owner"] == OWNER
        and confirmation["account"] == ACCOUNT and source and source[0] == confirmation["source_revision"]
        and len(same_task) == 1 and same_task[0]["version"] == confirmation["task_version"]
        and same_task[0]["status"] == "open" and same_task[0]["title"] == confirmation["title"]
        and freshness(confirmation["observed_at"], ctx) == "fresh"
    )


def refresh(scheduler, data):
    confirmation = data["confirmed_reminder"]
    ctx = context(data, "p01-local")
    ctx["now"] = scheduler.clock().isoformat()
    reference = stable_id("p01", ACCOUNT, confirmation["source_id"], confirmation["source_revision"],
                          confirmation["id"], confirmation["revision"], confirmation["anchor_at"])
    permitted = approved(data, confirmation, ctx)
    scheduler.set_channel(ACCOUNT, CHANNEL, True)
    # One fixture confirmation. Reconcile durable old registrations before enqueue/claim.
    old = scheduler.db.execute("SELECT DISTINCT source_ref FROM reminders WHERE account=?", (ACCOUNT,))
    for row in old.fetchall():
        if row["source_ref"] != reference or not permitted:
            scheduler.set_source(ACCOUNT, row["source_ref"], False)
    if permitted:
        scheduler.set_source(ACCOUNT, reference, True)
        scheduler.register(Reminder(ACCOUNT, reference, confirmation["id"], "due",
                                    confirmation["anchor_at"], CHANNEL, confirmation["title"]))
    return ctx, reference, permitted


def present(data, ctx, reference, permitted, alerts=()):
    row = data["confirmed_reminder"]
    due = {
        "candidate_id": reference, "task_id": row["task_id"], "alert_id": None,
        "account_ref": ACCOUNT, "source_ref": reference, "title": row["title"],
        "anchor_type": "due", "anchor_at": row["anchor_at"], "check_type": None,
        "evidence_ref": None, "scheduled_at": row["anchor_at"], "eligibility": "eligible",
        "delivery_state": "pending", "critical": False, "channel": CHANNEL,
        "channel_authorized": permitted, "observed_at": row["observed_at"],
        "freshness_status": freshness(row["observed_at"], ctx),
        "authorization_status": "authorized" if permitted else "revoked",
    }
    names = {(ACCOUNT, reference, reference): row["title"]} if permitted else {}
    candidates = [due]
    scoped = data["scope"] == {"owner": OWNER, "account": ACCOUNT, "channel": CHANNEL}
    for alert in alerts if scoped else ():
        if data["sources"].get(alert["source_id"]) != [alert["revision"], alert["message_id"]]:
            continue
        ident = stable_id(alert["alert_id"], alert["revision"])
        candidates.append({
            **due, "candidate_id": ident, "task_id": None, "alert_id": alert["alert_id"],
            "source_ref": alert["source_ref"], "title": alert["title"], "anchor_type": "alert",
            "anchor_at": alert["observed_at"], "scheduled_at": alert["observed_at"],
            "observed_at": alert["observed_at"], "freshness_status": freshness(alert["observed_at"], ctx),
            "critical": True, "channel_authorized": True, "authorization_status": "authorized",
        })
        names[ACCOUNT, alert["source_ref"], ident] = "Отключение охлаждения стенда"
    return build_reminders({"context": ctx, "candidates": candidates}, account_ref=ACCOUNT,
                           display_titles=names)


class LocalTransport:
    def __init__(self):
        self.receipts = {}

    def __call__(self, ident, channel, body):
        require(channel == CHANNEL and ident not in self.receipts, "external or repeated transport")
        self.receipts[ident] = body
        return "delivered"


def simulate(scheduler, data, transport):
    refresh(scheduler, data)
    scheduler.enqueue_due()
    return scheduler.simulate_dispatch(transport)

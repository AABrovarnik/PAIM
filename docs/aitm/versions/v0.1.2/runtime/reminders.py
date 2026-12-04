"""Scoped facts, deterministic PS03 decisions and canonical presentation."""

from dataclasses import dataclass
import re

from . import templates
from .validation import instant, reminder_decision, require, structure, validate_request, zone


@dataclass(frozen=True)
class CheckFact:
    """A check classification already verified by the source backend."""

    account_ref: str
    source_ref: str
    candidate_id: str
    fact_id: str
    check_type: str


DISPLAY_TITLE = re.compile(r"[a-zA-Zа-яА-ЯёЁ0-9][a-zA-Zа-яА-ЯёЁ0-9 .,_()\-]{0,79}")


def migrate_legacy_request(request):
    """Run after the historical input normalization, preserving candidate order."""
    return {
        **request,
        "candidates": [
            {**row, "check_type": "unknown" if row["anchor_type"] == "check" else None,
             "evidence_ref": None}
            for row in request["candidates"]
        ],
    }


def _scope(row):
    return row["account_ref"], row["source_ref"], row["candidate_id"]


def _verified_candidates(request, account_ref, trusted_facts):
    validate_request("ps03", request)
    require(isinstance(account_ref, str) and bool(account_ref), "missing trusted account")
    facts = set(trusted_facts)
    for row in request["candidates"]:
        account, source, candidate = _scope(row)
        require(account == account_ref, "foreign candidate account")
        ref = row["evidence_ref"]
        if ref is not None:
            require((ref["account_ref"], ref["source_ref"]) == (account, source)
                    and CheckFact(account, source, candidate, ref["fact_id"], row["check_type"]) in facts,
                    "unverified check evidence")
    return request["candidates"]


def _machine_item(row, context):
    decision, reason = reminder_decision(row, context, with_reason=True)
    template = None
    parameters = {}
    if decision == "notify":
        template = row["anchor_type"]
        if template == "check" and row["check_type"] != "unknown":
            template = row["check_type"]
        if template == "due" and row["anchor_at"] is not None:
            due = instant(row["anchor_at"])
            if due < instant(context["now"]):
                template = "due_elapsed"
            parameters = {
                "due_at": due.astimezone(zone(context["timezone"])).isoformat(),
                "timezone": context["timezone"],
            }
    return {
        "candidate_id": row["candidate_id"], "decision": decision, "reason_code": reason,
        "template_id": template, "parameters": parameters,
        "critical": row["critical"] and reason != "restricted",
    }


def _machine(context, candidates):
    items = [_machine_item(row, context) for row in candidates]
    coverage = context["coverage"]
    return {
        "run_id": context["run_id"], "registry_version": templates.VERSION,
        "status": "ok" if coverage == "complete" else "partial",
        "limitation_codes": [] if coverage == "complete" else ["coverage_" + coverage],
        "items": items,
        "digest_ids": [row["candidate_id"]
                       for row in sorted(items, key=lambda row: not row["critical"])[:3]],
    }


def validate_machine(request, machine, *, account_ref=None, trusted_facts=()):
    candidates = _verified_candidates(request, account_ref, trusted_facts)
    structure("ps03.response", machine)
    require(machine == _machine(request["context"], candidates),
            "unsafe or noncanonical PS03 decision, template, parameters or digest IDs")
    return candidates


def _approved_title(candidate, display_titles):
    approved = display_titles.get(_scope(candidate))
    if isinstance(approved, str) and DISPLAY_TITLE.fullmatch(approved):
        return approved
    return None


def _presentation(machine, candidates, display_titles):
    rendered = []
    summaries = {}
    for item, candidate in zip(machine["items"], candidates):
        ident = item["candidate_id"]
        reason = item["reason_code"]
        rationale = templates.REASONS[reason]
        template = item["template_id"]
        title = None if reason == "restricted" else _approved_title(candidate, display_titles)
        text = None
        if template is not None:
            label = templates.NOTIFICATIONS[template]
            if title is not None:
                label += f": «{title}»"
            text = label + "."
            params = item["parameters"]
            if params:
                text += f" {params['due_at']} ({params['timezone']})."
        summary = text if text is not None else rationale
        if reason == "freshness_stale" and title is not None:
            summary = f"«{title}»: {rationale[0].lower()}{rationale[1:]}"
        summaries[ident] = summary
        rendered.append({
            "candidate_id": ident, "decision": item["decision"], "critical": item["critical"],
            "text": text, "rationale": rationale,
        })
    return {
        "run_id": machine["run_id"], "status": machine["status"],
        "items": rendered, "digest": [summaries[ident] for ident in machine["digest_ids"]],
        "limitations": [templates.LIMITATIONS[code] for code in machine["limitation_codes"]],
    }


def validate_presentation(request, machine, presentation, *, account_ref, trusted_facts=(),
                          display_titles=None):
    candidates = validate_machine(request, machine, account_ref=account_ref, trusted_facts=trusted_facts)
    structure("ps03.presentation", presentation)
    require(presentation == _presentation(machine, candidates, display_titles or {}),
            "unsafe or noncanonical PS03 presentation")


def build_reminders(request, *, account_ref, trusted_facts=(), display_titles=None):
    """Generate machine and presentation contracts without a model dependency."""
    trusted_facts = tuple(trusted_facts)
    candidates = _verified_candidates(request, account_ref, trusted_facts)
    machine = _machine(request["context"], candidates)
    presentation = _presentation(machine, candidates, display_titles or {})
    validate_presentation(request, machine, presentation, account_ref=account_ref,
                          trusted_facts=trusted_facts, display_titles=display_titles)
    return machine, presentation

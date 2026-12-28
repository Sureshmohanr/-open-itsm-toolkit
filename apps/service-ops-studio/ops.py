"""Read-only ITSM operations analytics.

Rules are illustrative and must be adapted to an approved operational policy.
No diagnosis, change authorization, priority update or record write is performed.
The due-date metric is elapsed wall-clock time, not a contractual SLA.
"""
from collections import Counter, defaultdict
import re
import unicodedata

import engine as E

PRIORITY_MATRIX = (
    ("P1", "P2", "P3"),
    ("P2", "P3", "P4"),
    ("P3", "P4", "P4"),
)
LEVELS = {"high": 1, "medium": 2, "low": 3, "1": 1, "2": 2, "3": 3}
LEVEL_LABELS = {1: "high", 2: "medium", 3: "low"}
PROBLEM_CONTROLS = (
    "Root cause", "RCA evidence", "Permanent fix",
    "Corrective action owner", "Effectiveness validation",
)
DEADLINE_BASIS = (
    "Continuous elapsed wall-clock time: record creation to the latest audited "
    "restoration; reopened records remain active and retain their due date. "
    "The due date is illustrative, not a contractual SLA. No business-hours "
    "calendar, pause, exclusion or contract interpretation is applied."
)
MAX_CANDIDATES = 20


def _level(value):
    if type(value) is int and value in LEVEL_LABELS:
        return value
    if isinstance(value, str) and value.strip().casefold() in LEVELS:
        return LEVELS[value.strip().casefold()]
    raise ValueError("Impact and urgency must be high, medium or low (1–3)")


def priority_advice(impact, urgency):
    """Return an illustrative 3x3 matrix recommendation, never a decision."""
    i, u = _level(impact), _level(urgency)
    priority = PRIORITY_MATRIX[i - 1][u - 1]
    return {
        "impact": LEVEL_LABELS[i], "urgency": LEVEL_LABELS[u],
        "recommended_priority": priority,
        "major_incident_candidate": priority == "P1",
        "note": ("Illustrative impact/urgency matrix only. Confirm evidence, "
                 "business impact and approved policy; P1 is a major-incident "
                 "review candidate, not an automatic declaration."),
    }


def _record(db, ident, expected):
    record = E.get(db, ident)
    if record["kind"] not in expected:
        raise ValueError("Select a " + " or ".join(sorted(expected)) + " record")
    return record


def _normal_title(title):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", title).casefold()))


def _neighbours(links, ident, relations=None):
    """Explicit direct references only; incoming and outgoing links are recorded."""
    for link in links:
        if relations is not None and link["relation"] not in relations:
            continue
        if link["source"] == ident:
            yield link["target"], link["relation"], "outgoing"
        elif link["target"] == ident:
            yield link["source"], link["relation"], "incoming"


def _index_scope(records, links):
    kinds = {record["id"]: record["kind"] for record in records}
    result = defaultdict(set)
    # These indicate association with managed components, not proven impact.
    for link in links:
        a, b = link["source"], link["target"]
        if link["relation"] not in ("related_to", "affects", "depends_on"):
            continue
        if kinds.get(a) in E.SCOPE_KINDS:
            result[b].add(a)
        if kinds.get(b) in E.SCOPE_KINDS:
            result[a].add(b)
    return result


def _snapshot(db, ident):
    records = E.list_records(db)
    links = E.links(db)
    by_id = {r["id"]: r for r in records}
    scope = _index_scope(records, links)
    related = {}
    for other, relation, direction in _neighbours(links, ident):
        related.setdefault(other, []).append({"relation": relation, "direction": direction})
    return records, by_id, scope, related


def _references(by_id, related, kind):
    return [
        {"id": rid, "title": by_id[rid]["title"], "status": by_id[rid]["status"],
         "relations": related[rid]}
        for rid in sorted(related)
        if rid in by_id and by_id[rid]["kind"] == kind
    ]


def _candidate_incidents(record, records, scope, related, title_match):
    candidates = []
    ident = record["id"]
    normalized = _normal_title(record["title"])
    for other in records:
        rid = other["id"]
        if other["kind"] != "incident" or rid == ident or rid in related:
            continue
        shared = sorted(scope[ident] & scope[rid])
        same_title = bool(title_match and normalized and normalized == _normal_title(other["title"]))
        if same_title or shared:
            reasons = []
            if same_title:
                reasons.append("normalized exact title")
            if shared:
                reasons.append("shared explicitly linked component")
            candidates.append({
                "id": rid, "title": other["title"], "status": other["status"],
                "reasons": reasons, "shared_components": shared,
            })
    candidates.sort(key=lambda c: (-len(c["reasons"]), c["id"]))
    return candidates[:MAX_CANDIDATES], len(candidates)


def _as_of(value):
    # Stored lifecycle timestamps have whole-second UTC resolution.
    return E.date(E.iso(E.date(value) if value is not None else E.now()))


def sla_report(db, ident, as_of=None):
    """Evaluate an incident/request due date using audited lifecycle timestamps.

    An open record stays in the active cohort. A terminal record is only
    measurable when an actual restoration transition is present; last edit
    timestamps are not completion times. `as_of` must be contemporaneous with
    current data, not used to reconstruct history.
    """
    r = _record(db, ident, {"incident", "request"})
    moment = _as_of(as_of)
    created = E.date(r["created"])
    due = E.date(r["due"]) if r["due"] else None
    events = [
        dict(row) for row in db.execute(
            "SELECT id,at,detail FROM audit WHERE record_id=? AND action='transition' ORDER BY id",
            (ident,),
        )
    ]
    if moment < created or any(E.date(row["at"]) > moment for row in events):
        raise ValueError("As-of time predates record creation or later lifecycle evidence")
    completed = [
        row for row in events if row["detail"].startswith("in_progress -> resolved: ")
    ]
    reopens = [
        row for row in events
        if row["detail"].startswith(("resolved -> in_progress: ", "closed -> open: "))
    ]
    result = {
        "record": ident, "kind": r["kind"], "status": r["status"],
        "as_of": E.iso(moment), "created": r["created"], "due": r["due"],
        "completed_at": None, "elapsed_minutes": None, "remaining_minutes": None,
        "classification": "unmeasurable", "reason": "",
        "reopened_count": len(reopens), "basis": DEADLINE_BASIS,
    }
    if not due:
        result["reason"] = "No declared due date"
        return result
    if due < created:
        result["reason"] = "Declared due date precedes record creation"
        return result
    if r["status"] in E.TERMINAL:
        if (not completed or E.date(completed[-1]["at"]) < created or
                (reopens and completed[-1]["id"] < reopens[-1]["id"])):
            result["reason"] = "No valid audited restoration timestamp for the current resolution"
            return result
        finish = E.date(completed[-1]["at"])
        result["completed_at"] = E.iso(finish)
        result["classification"] = "met" if finish <= due else "breached"
        result["reason"] = "Latest audited restoration compared with declared due date"
    else:
        finish = moment
        result["classification"] = "active_overdue" if moment > due else "active_within_due"
        result["reason"] = "Active record; not a completed SLA observation"
    result["elapsed_minutes"] = round((finish - created).total_seconds() / 60, 2)
    result["remaining_minutes"] = round((due - finish).total_seconds() / 60, 2)
    return result


def incident_report(db, ident):
    """Return triage evidence, linked problem records and correlation candidates."""
    r = _record(db, ident, {"incident"})
    records, by_id, scope, related = _snapshot(db, ident)
    fields = r["fields"]
    missing = []
    if not r["owner"]:
        missing.append("Named owner")
    if not fields.get("Symptoms", "").strip():
        missing.append("Symptoms")
    if not fields.get("Impact evidence", "").strip():
        missing.append("Impact evidence")
    advice = None
    try:
        advice = priority_advice(fields.get("Impact level"), fields.get("Urgency level"))
    except ValueError:
        for field in ("Impact level", "Urgency level"):
            try:
                _level(fields.get(field))
            except ValueError:
                missing.append(field + " (high, medium or low)")
    if r["status"] in E.TERMINAL:
        if not fields.get("Resolution", "").strip():
            missing.append("Resolution")
        if not fields.get("Restoration validation", "").strip():
            missing.append("Restoration validation")
    similar, count = _candidate_incidents(r, records, scope, related, True)
    return {
        "record": ident, "status": r["status"], "recorded_priority": r["priority"],
        "priority_advice": advice,
        "priority_mismatch": advice["recommended_priority"] != r["priority"] if advice else None,
        "major_incident_review": bool(r["priority"] == "P1" or (
            advice and advice["major_incident_candidate"])),
        "missing_evidence": missing,
        "triage_evidence_complete": not missing,
        "linked_components": sorted(scope[ident]),
        "linked_problems": _references(by_id, related, "problem"),
        "linked_incidents": _references(by_id, related, "incident"),
        "correlation_candidates": similar,
        "candidate_count": count,
        "deadline": sla_report(db, ident),
        "note": ("Explicit associations and title/component similarity are investigation "
                 "leads, not a causal diagnosis. Never promote priority or declare "
                 "a major incident automatically."),
    }


def problem_report(db, ident):
    """Inspect RCA evidence completeness and directly linked incident records."""
    r = _record(db, ident, {"problem"})
    records, by_id, scope, related = _snapshot(db, ident)
    fields = r["fields"]
    missing = [c for c in PROBLEM_CONTROLS if not fields.get(c, "").strip()]
    if not r["owner"]:
        missing.append("Named owner")
    linked = _references(by_id, related, "incident")
    candidates, count = _candidate_incidents(r, records, scope, related, False)
    return {
        "record": ident, "status": r["status"],
        "missing_evidence": missing,
        "evidence_complete": not missing,
        "evidence_coverage": round(100 * (len(PROBLEM_CONTROLS) + 1 - len(missing)) /
                                   (len(PROBLEM_CONTROLS) + 1)),
        "known_error_recorded": bool(fields.get("Known error", "").strip()),
        "linked_components": sorted(scope[ident]),
        "linked_incidents": linked,
        "linked_incident_count": len(linked),
        "linked_active_incidents": [r["id"] for r in linked if r["status"] not in E.TERMINAL],
        "correlation_candidates": candidates,
        "candidate_count": count,
        "note": ("RCA completeness checks only for declared values. A linked incident "
                 "is not proof of causation; proactive problems may have no incidents. "
                 "Validate cause, corrective action and effectiveness with a reviewer."),
    }


def service_report(db, as_of=None):
    """Roll up current operational signals; undefined percentages remain null."""
    moment = _as_of(as_of)
    items = E.list_records(db)
    incidents = [r for r in items if r["kind"] == "incident"]
    active = [r for r in incidents if r["status"] not in E.TERMINAL]
    reports = [sla_report(db, r["id"], E.iso(moment))
               for r in items if r["kind"] in ("incident", "request")]
    deadline_counts = Counter(r["classification"] for r in reports)
    met, breached = deadline_counts["met"], deadline_counts["breached"]
    completed = met + breached
    groups = defaultdict(list)
    for r in incidents:
        title = _normal_title(r["title"])
        if title:
            groups[title].append(r["id"])
    repeated = [
        {"normalized_title": title, "records": sorted(ids)}
        for title, ids in groups.items() if len(ids) > 1
    ]
    repeated.sort(key=lambda g: (-len(g["records"]), g["normalized_title"]))
    rca_missing = [
        r["id"] for r in items if r["kind"] == "problem" and (
            not r["owner"] or any(not r["fields"].get(c, "").strip() for c in PROBLEM_CONTROLS))
    ]
    return {
        "as_of": E.iso(moment), "record_count": len(items),
        "active_incidents": len(active),
        "active_incidents_by_priority": {p: sum(r["priority"] == p for r in active) for p in E.PRI},
        "unassigned_active_incidents": sorted(r["id"] for r in active if not r["owner"]),
        "repeated_title_groups": repeated[:MAX_CANDIDATES],
        "repeated_title_group_count": len(repeated),
        "problem_evidence_gaps": sorted(rca_missing),
        "deadline_measurement": {
            "eligible_records": len(reports), "completed_measurable": completed,
            "met": met, "breached": breached,
            "attainment_percent": round(100 * met / completed, 2) if completed else None,
            "active_overdue": sorted(r["record"] for r in reports if r["classification"] == "active_overdue"),
            "active_within_due": sorted(r["record"] for r in reports if r["classification"] == "active_within_due"),
            "unmeasurable": sorted(r["record"] for r in reports if r["classification"] == "unmeasurable"),
            "denominator": "Incident and request records with declared due dates and valid audited restoration timestamps.",
            "basis": DEADLINE_BASIS,
        },
        "notice": "Operational observations only; no real SLA or root cause is inferred.",
    }


def report(db, record_id=None):
    """Common review-panel shape; inspect a selected record or the current portfolio."""
    records = [r for r in E.list_records(db) if r["kind"] in ("incident", "request", "problem")]
    if record_id is not None:
        record = _record(db, record_id, {"incident", "request", "problem"})
        records = [record]
    records.sort(key=lambda r: (r["status"] in E.TERMINAL, E.PRI.index(r["priority"]), -r["id"]))
    # Bound detail rows for the local browser; the portfolio metric covers all records.
    total = len(records)
    records = records[:50]
    rows = []
    for r in records:
        ident = r["id"]
        sources = {ident}
        actions = []
        if r["kind"] == "incident":
            detail = incident_report(db, ident)
            gaps = list(detail["missing_evidence"])
            sources.update(detail["linked_components"])
            sources.update(x["id"] for x in detail["linked_problems"] + detail["linked_incidents"]
                           + detail["correlation_candidates"])
            if detail["priority_mismatch"]:
                gaps.append("Recorded priority differs from illustrative matrix")
                actions.append("Review impact, urgency and current priority; do not change it automatically")
            if detail["major_incident_review"]:
                actions.append("Review major-incident criteria and confirm escalation owner")
            if detail["candidate_count"]:
                actions.append("Review candidate incidents; similarity does not establish cause")
            classification = detail["deadline"]["classification"]
            if classification == "unmeasurable":
                gaps.append(detail["deadline"]["reason"])
            elif classification == "active_overdue":
                actions.append("Review elapsed due-date exception and stakeholder communications")
            elif classification == "breached":
                actions.append("Review completed due-date exception and improvement opportunities")
        elif r["kind"] == "problem":
            detail = problem_report(db, ident)
            gaps = list(detail["missing_evidence"])
            sources.update(detail["linked_components"])
            sources.update(x["id"] for x in detail["linked_incidents"] + detail["correlation_candidates"])
            if detail["candidate_count"]:
                actions.append("Assess candidate incident correlation; confirm independently")
            if detail["missing_evidence"]:
                actions.append("Gather missing RCA or corrective-action evidence")
            else:
                actions.append("Independently validate root cause, correction and effectiveness")
        else:
            detail = sla_report(db, ident)
            gaps = [] if r["owner"] else ["Named owner"]
            if detail["classification"] == "unmeasurable":
                gaps.append(detail["reason"])
            if detail["classification"] == "active_overdue":
                actions.append("Review elapsed due-date exception with the fulfillment owner")
            elif detail["classification"] == "breached":
                actions.append("Review the completed due-date exception with the fulfillment owner")
            if not r["fields"].get("Fulfillment plan", "").strip():
                gaps.append("Fulfillment plan")
        if gaps:
            actions.append("Review missing or inconsistent declared evidence")
        rows.append({
            "id": ident, "kind": r["kind"], "title": r["title"], "status": r["status"],
            "gaps": gaps, "actions": actions or ["Continue human review against approved policy"],
            "sources": sorted(sources), "detail": detail,
        })
    summary = {"eligible_records": total, "displayed_records": len(rows),
               "displayed_with_gaps": sum(bool(row["gaps"]) for row in rows)}
    metrics = service_report(db) if record_id is None else None
    return {
        "summary": summary, "records": rows, "metrics": metrics,
        "notice": ("Read-only illustrative review. At most 50 prioritized detail rows; "
                   "portfolio metrics include all records. No actions, priority decisions, "
                   "major-incident declarations or proof of causality are made."),
    }

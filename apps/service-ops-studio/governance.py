"""Read-only governance review of declared evidence and record relationships.

This module deliberately does not approve, execute, or alter any record.  Its
rules are illustrative review prompts, not an organization's change policy.
"""
from collections import Counter, defaultdict
import unicodedata

import engine as E


KINDS = ("change", "release", "deployment", "project", "asset", "ci")
CLASS_GUIDANCE = {
    "standard": (
        "Verify that the activity matches an authorized repeatable model, "
        "including its scope, risk limits, and permitted exceptions."
    ),
    "normal": "Follow the applicable planned assessment and approval path.",
    "expedited": (
        "Verify the documented deadline and why the ordinary planned path "
        "cannot meet it; obtain the required authorization."
    ),
    "emergency": (
        "Validate the immediate restoration or harm-prevention rationale, "
        "affected service, authority, recovery plan, and retrospective review."
    ),
}


def _tag(value):
    """Normalize capitalization, Unicode presentation and surrounding spaces.

    Do not collapse internal whitespace or punctuation: the organization may
    use those characters to distinguish otherwise similar asset identifiers.
    """
    return unicodedata.normalize("NFC", value).strip().casefold()


def _prerequisites(items, adjacency, start):
    """Traverse directed prerequisites, returning one concrete cycle if present.

    Iterative DFS prevents infinite traversal and Python recursion overflow.
    An encounter with a currently visiting node proves a cycle; encountering
    a completed node does not (it may be a shared prerequisite).
    """
    found = set()
    visiting = {start: 0}
    finished = set()
    path = [start]
    stack = [iter(sorted(adjacency.get(start, set())))]
    cycle_path = []
    while stack:
        try:
            current = next(stack[-1])
        except StopIteration:
            finished.add(path[-1])
            visiting.pop(path.pop())
            stack.pop()
            continue
        if current not in items:
            continue
        if current != start:
            found.add(current)
        if current in visiting:
            if not cycle_path:
                cycle_path = path[visiting[current]:] + [current]
        elif current not in finished:
            visiting[current] = len(path)
            path.append(current)
            stack.append(iter(sorted(adjacency.get(current, set()))))
    return sorted(found), cycle_path


def report(db, record_id=None):
    """Return governance review findings and record-ID citations.

    The optional record ID limits *output*, not evidence evaluation. Duplicate
    identifiers, dependency paths and linked record states must still be
    evaluated against the complete local register. Missing links indicate a
    documentation gap, never proof that no operational dependency exists.
    """
    if record_id is not None:
        E.record_id(record_id)
    items = {r["id"]: r for r in E.list_records(db)}
    if record_id is not None:
        selected = E.get(db, record_id)
        if selected["kind"] not in KINDS:
            raise ValueError("Select a change, release, deployment, project, asset or CI")

    relations = E.links(db)
    neighbors = defaultdict(set)
    adjacency = defaultdict(set)
    for link in relations:
        source, target = link["source"], link["target"]
        neighbors[source].add(target)
        neighbors[target].add(source)
        if link["relation"] == "depends_on":
            adjacency[source].add(target)

    tags = defaultdict(list)
    for item in items.values():
        if item["kind"] == "asset":
            tag = _tag(item["fields"].get("Asset tag", ""))
            if tag:
                tags[tag].append(item["id"])

    change_reports = {}

    def change_review(i):
        if i not in change_reports:
            change_reports[i] = E.change_report(db, i)
        return change_reports[i]

    records = []
    for i, item in sorted(items.items()):
        kind = item["kind"]
        if kind not in KINDS or (record_id is not None and i != record_id):
            continue
        row = {
            "id": i, "kind": kind, "title": item["title"],
            "status": item["status"], "gaps": [], "actions": [],
            "sources": [i], "details": {},
        }
        sources = {i}

        def gap(message, action, evidence=()):
            row["gaps"].append(message)
            row["actions"].append(action)
            sources.update(evidence)

        direct = sorted(adjacency[i])
        prerequisite_ids, cycle_path = _prerequisites(items, adjacency, i)
        linked_ids = sorted(neighbors[i])
        sources.update(prerequisite_ids)
        sources.update(linked_ids)
        row["details"]["declared_links"] = linked_ids
        row["details"]["direct_prerequisites"] = direct
        row["details"]["transitive_prerequisites"] = prerequisite_ids
        row["details"]["example_prerequisite_cycle"] = cycle_path
        if cycle_path:
            gap(
                "Reachable dependency cycle: " + " → ".join("#" + str(x) for x in cycle_path) + ".",
                "Review dependency directions; break or document the cycle before relying on sequencing.",
                cycle_path,
            )

        if kind == "change":
            # Reuse, rather than redefine, the existing enforceable engine rules.
            engine_review = change_review(i)
            row["details"]["engine_ready"] = engine_review["ready"]
            row["details"]["engine_coverage"] = engine_review["coverage"]
            row["details"]["affected_scope"] = engine_review["affected"]
            row["details"]["conflicting_changes"] = [x["id"] for x in engine_review["conflicts"]]
            row["details"]["freeze_conflicts"] = engine_review["freeze_conflicts"]
            sources.update(engine_review["affected"])
            for missing in engine_review["missing"]:
                gap("Engine control: " + missing, "Complete or correct this declared control and rerun readiness.")
            for conflict in engine_review["conflicts"]:
                gap(
                    "Overlapping change #" + str(conflict["id"]) + " shares declared affected scope.",
                    "Resolve the shared-scope schedule conflict and document the revised plan.",
                    [conflict["id"], *conflict["shared"]],
                )
            for freeze_id in engine_review["freeze_conflicts"]:
                gap(
                    "Change window conflicts with freeze #" + str(freeze_id) + ".",
                    "Reschedule or obtain a documented exception through the governing policy; do not bypass the engine.",
                    [freeze_id],
                )
            raw_class = item["fields"].get("Proposed change class", "").casefold()
            declared = raw_class if raw_class in CLASS_GUIDANCE else None
            row["details"]["declared_class"] = declared
            row["details"]["class_state"] = (
                "declared" if declared else "unrecognized" if raw_class else "undeclared"
            )
            if declared:
                row["details"]["classification_guidance"] = CLASS_GUIDANCE[declared]
            elif not raw_class:
                gap(
                    "Change class has not been declared.",
                    "Record the proposed class and the governing policy's rationale; do not infer it from priority.",
                )
            # Existing engine reports unknown classes and class-specific blank fields.
            incident_ids = [x for x in linked_ids if items[x]["kind"] == "incident"]
            active_incidents = [x for x in incident_ids if items[x]["status"] not in E.TERMINAL]
            row["details"]["linked_incidents"] = incident_ids
            row["details"]["active_linked_incidents"] = active_incidents
            if declared == "emergency" and not active_incidents:
                gap(
                    "No active incident is linked to the declared emergency change.",
                    "Link relevant restoration evidence or document the immediate non-incident harm-prevention case under local policy.",
                    incident_ids,
                )
            if declared == "expedited" and active_incidents:
                gap(
                    "An active incident is linked to the declared expedited change.",
                    "Check whether this is restoration or urgent planned work; the relationship alone does not decide the class.",
                    active_incidents,
                )
        else:
            required = E.MODULES[kind][1].split("|")
            missing_fields = [name for name in required if not item["fields"].get(name, "").strip()]
            row["details"]["declared_field_coverage"] = round(100 * (len(required)-len(missing_fields))/len(required))
            for name in missing_fields:
                gap("Missing declared field: " + name, "Supply and verify the relevant evidence for this field.")
            if not item["owner"].strip():
                gap("No named record owner.", "Assign an accountable owner and verify responsibility.")

        if kind in ("release", "deployment", "project"):
            if kind in ("release", "deployment") and not item["start"]:
                gap("No delivery window is recorded.", "Capture a planned start and end before coordinating implementation.")
            if kind == "project" and not item["due"] and not item["end"]:
                gap("No project delivery boundary is recorded.", "Capture a milestone due date or planned end and validate it with the project owner.")

            expected = {
                "release": {"change"},
                "deployment": {"release", "change"},
                "project": {"task", "change", "release", "deployment", "project"},
            }[kind]
            # A simple association is not an explicit prerequisite.  Scope
            # links also do not establish release/change execution sequence.
            relevant_direct = [x for x in direct if items[x]["kind"] in expected]
            relevant_linked = [x for x in linked_ids if items[x]["kind"] in expected]
            row["details"]["supporting_dependencies"] = relevant_direct
            row["details"]["supporting_associations"] = relevant_linked
            if not relevant_direct:
                if relevant_linked:
                    gap(
                        "Supporting records are linked, but no explicit prerequisite is declared.",
                        "Review whether the supporting record is a prerequisite; if so, use a directed depends_on link.",
                        relevant_linked,
                    )
                else:
                    gap(
                        "No supporting work or change records are linked.",
                        "Link the relevant delivery work and document its execution sequence.",
                    )
        if kind in ("change", "release", "deployment", "project"):
            outstanding = [x for x in prerequisite_ids if items[x]["status"] not in E.TERMINAL]
            row["details"]["incomplete_prerequisites"] = outstanding
            if outstanding:
                gap(
                    "Declared prerequisites are not completed: " + ", ".join("#" + str(x) for x in outstanding) + ".",
                    "Confirm prerequisite owner, acceptance and completion before depending on the outcome.",
                    outstanding,
                )
            pending_changes = [
                x for x in prerequisite_ids
                if items[x]["kind"] == "change" and items[x]["status"] not in E.TERMINAL
                and not change_review(x)["ready"]
            ]
            row["details"]["prerequisite_changes_with_engine_blockers"] = pending_changes
            if pending_changes:
                gap(
                    "Prerequisite changes have engine readiness blockers: " + ", ".join("#" + str(x) for x in pending_changes) + ".",
                    "Review these source changes and resolve their evidence or calendar blockers.",
                    pending_changes,
                )

        if kind in ("asset", "ci"):
            mapped_assets_or_cis = [x for x in linked_ids if items[x]["kind"] in ("asset", "ci")]
            impact_paths = [x for x in E.impact(db, i) if items[x["id"]]["kind"] == "service"]
            row["details"]["service_impact_paths"] = [x["path"] for x in impact_paths]
            sources.update(y for x in impact_paths for y in x["path"])
            if not mapped_assets_or_cis and not impact_paths:
                gap(
                    "No configuration relationship or downstream service path is recorded.",
                    "Verify the asset-to-CI or service dependency mapping; don't assume the record is operationally isolated.",
                )
            elif not impact_paths:
                gap(
                    "No downstream service impact path is recorded.",
                    "Validate and document the directional dependency to affected services, or record why none is expected.",
                    mapped_assets_or_cis,
                )
            if kind == "asset":
                tag = _tag(item["fields"].get("Asset tag", ""))
                duplicates = sorted(x for x in tags[tag] if x != i) if tag else []
                row["details"]["duplicate_asset_tag_records"] = duplicates
                if duplicates:
                    gap(
                        "Asset tag matches other recorded asset identifiers: " + ", ".join("#" + str(x) for x in duplicates) + ".",
                        "Reconcile the identifiers, lifecycle status and source inventory before editing or consolidating records.",
                        duplicates,
                    )

        row["details"]["review_state"] = "attention" if row["gaps"] else "no_declared_gaps"
        row["sources"] = sorted(sources)
        records.append(row)

    return {
        "summary": {
            "total": len(records),
            "attention": sum(bool(r["gaps"]) for r in records),
            "active_attention": sum(bool(r["gaps"]) and r["status"] not in E.TERMINAL for r in records),
            "by_kind": dict(sorted(Counter(r["kind"] for r in records).items())),
        },
        "records": records,
        "notice": (
            "Read-only, illustrative governance review. Results describe declared evidence, "
            "not verified evidence quality, complete impact, or authorization. No action or approval is performed."
        ),
    }

"""Versioned, data-only governance policy, CAB and bounded CMDB import.

Authorization belongs to the protected API: it must supply an authenticated
actor and enforce an appropriate role for every mutating function. This
library is not an authentication boundary or an integration executor.
"""
import hashlib
import hmac
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict

import engine as E


DEFAULT_POLICY = {
    "cab_quorum": 1,
    "gates": {"change": {"cab_required": True, "required_fields": ["Proposed change class"]}},
}
CMDB_KINDS = {"asset", "ci", "service"}
CMDB_RELATIONS = {"depends_on", "affects", "related_to"}
MAX_IMPORT_RECORDS = 100
MAX_IMPORT_LINKS = 300
MAX_IMPORT_BYTES = 60 * 1024
PLUGIN_CAPABILITIES = {"records.read", "reports.read", "cmdb.import.preview"}


def _json(value):
    try:
        return json.dumps(value, ensure_ascii=True, sort_keys=True,
                          separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid JSON data") from exc


def _digest(value):
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _actor(value):
    return E.string(value, 120, True).casefold()


def _version(value):
    if type(value) is not int or not 1 <= value <= 2**63-1:
        raise ValueError("Invalid version")
    return value


def _object(value, required, optional=()):
    if not isinstance(value, dict) or not required.issubset(value):
        raise ValueError("Missing required object fields")
    if set(value) - required - set(optional):
        raise ValueError("Unknown object fields")
    return value


def _validate_policy(policy):
    _object(policy, {"cab_quorum", "gates"})
    quorum = policy["cab_quorum"]
    if type(quorum) is not int or not 1 <= quorum <= 5:
        raise ValueError("CAB quorum must be an integer from one to five")
    gates = policy["gates"]
    if not isinstance(gates, dict) or set(gates) - set(E.MODULES):
        raise ValueError("Unknown module in policy")
    result = {}
    for kind, gate in gates.items():
        _object(gate, {"cab_required", "required_fields"})
        required_fields = gate["required_fields"]
        if type(gate["cab_required"]) is not bool or not isinstance(required_fields, list):
            raise ValueError("Invalid gate settings")
        allowed = E.MODULES[kind][1].split("|")
        if len(required_fields) > len(allowed) or any(
            not isinstance(field, str) or field not in allowed for field in required_fields
        ):
            raise ValueError("Unknown required evidence field")
        if len(set(required_fields)) != len(required_fields):
            raise ValueError("Duplicate required field")
        result[kind] = {"cab_required": gate["cab_required"], "required_fields": sorted(required_fields)}
    return {"cab_quorum": quorum, "gates": result}


def init_governance(db):
    """Install additive tables and default policy under a single writer lock."""
    with E.write_transaction(db):
        db.execute("""CREATE TABLE IF NOT EXISTS governance_policy (
            id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL,
            payload TEXT NOT NULL, updated_by TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS cab_requests (
            id INTEGER PRIMARY KEY, record_id INTEGER NOT NULL REFERENCES records(id),
            record_version INTEGER NOT NULL, policy_version INTEGER NOT NULL,
            fingerprint TEXT NOT NULL, requested_by TEXT NOT NULL,
            requested_at TEXT NOT NULL, quorum INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected')),
            version INTEGER NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS cab_votes (
            request_id INTEGER NOT NULL REFERENCES cab_requests(id),
            reviewer TEXT NOT NULL, decision TEXT NOT NULL CHECK(decision IN ('approve','reject')),
            note TEXT NOT NULL, at TEXT NOT NULL,
            PRIMARY KEY(request_id,reviewer)
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS cab_record_idx ON cab_requests(record_id,id)")
        db.execute(
            "INSERT OR IGNORE INTO governance_policy VALUES (1,1,?,?,?)",
            (_json(_validate_policy(DEFAULT_POLICY)), "system", E.iso(E.now())),
        )


def get_policy(db):
    row = db.execute("SELECT version,payload,updated_by,updated_at FROM governance_policy WHERE id=1").fetchone()
    if row is None:
        raise ValueError("Governance policy not initialized")
    return {"version": row["version"], "policy": json.loads(row["payload"]),
            "updated_by": row["updated_by"], "updated_at": row["updated_at"]}


def set_policy(db, policy, expected_version, actor):
    actor = _actor(actor)
    expected_version = _version(expected_version)
    policy = _validate_policy(policy)
    with E.write_transaction(db):
        old = get_policy(db)
        if old["version"] != expected_version:
            raise ValueError("Stale policy version; refresh")
        cur = db.execute(
            "UPDATE governance_policy SET version=version+1,payload=?,updated_by=?,updated_at=? WHERE id=1 AND version=?",
            (_json(policy), actor, E.iso(E.now()), expected_version),
        )
        if cur.rowcount != 1:
            raise ValueError("Stale policy version; refresh")
        E.log(db, None, "governance_policy", f"Policy version {expected_version+1} set by {actor}")
        return get_policy(db)


def _gate(record, policy):
    return policy["policy"]["gates"].get(record["kind"], {"cab_required": False, "required_fields": []})


def _missing_fields(record, policy):
    return [field for field in _gate(record, policy)["required_fields"]
            if not record["fields"].get(field, "").strip()]


def _engine_gate(db, record):
    # Existing safeguards remain mandatory and no configurable policy may
    # replace or lower their requirements.
    if record["kind"] == "change" and not E.change_report(db, record["id"])["ready"]:
        raise ValueError("Change assurance blockers must be resolved")
    if record["kind"] == "freeze" and (
        not record["start"] or not record["owner"] or not record["fields"].get("Reason")
    ):
        raise ValueError("Freeze requires window, owner, and reason")


def _fingerprint(db, record):
    """Bind votes to exact declared content and represented impact/dependency context.

    Exclude the reviewed record's status/version from the digest because the
    known review -> approved transition increments them. All other linked
    record versions remain relevant and invalidate a prior review if revised.
    """
    rid = record["id"]
    links = E.links(db)
    dependencies = defaultdict(set)
    neighbors = set()
    for link in links:
        s, t, relation = link["source"], link["target"], link["relation"]
        if s == rid:
            neighbors.add(t)
        elif t == rid:
            neighbors.add(s)
        if relation == "depends_on":
            dependencies[s].add(t)
    context = set(neighbors)
    stack = list(dependencies[rid])
    seen = {rid}
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        context.add(current)
        stack.extend(dependencies[current] - seen)
    context.update(x["id"] for x in E.impact(db, rid))
    context.discard(rid)
    ids = context | {rid}
    context_links = [
        (x["source"], x["target"], x["relation"]) for x in links
        if x["source"] in ids and x["target"] in ids
    ]
    # A link between known context and a new record raises the context node's
    # version even if it does not expand represented impact.
    versions = [(i, E.get(db, i)["version"]) for i in sorted(context)]
    snapshot = {key: record[key] for key in
                ("id", "kind", "title", "description", "owner", "priority", "fields", "due", "start", "end")}
    return _digest({"record": snapshot, "context_versions": versions, "context_links": context_links})


def _effective(db, record, policy, request):
    if request is None:
        return "not_requested", None
    # Implementation may proceed only from an approved snapshot whose version
    # advanced exactly once from the CAB review. Reopening requires re-review.
    valid_version = (request["record_version"] == record["version"] if record["status"] == "review"
                     else record["status"] == "approved" and request["record_version"] + 1 == record["version"])
    if not valid_version:
        return "stale", "Record no longer matches the reviewed version or state"
    if policy["version"] != request["policy_version"]:
        return "stale", "Policy version changed"
    if _fingerprint(db, record) != request["fingerprint"]:
        return "stale", "Declared content or linked context changed"
    return request["status"], None


def approval_status(db, record_id):
    record = E.get(db, record_id)
    policy = get_policy(db)
    latest = db.execute(
        "SELECT * FROM cab_requests WHERE record_id=? ORDER BY id DESC LIMIT 1", (record_id,)
    ).fetchone()
    approval = None
    if latest:
        approval = dict(latest)
        approval["votes"] = [dict(row) for row in db.execute(
            "SELECT reviewer,decision,note,at FROM cab_votes WHERE request_id=? ORDER BY reviewer", (latest["id"],)
        )]
        status, reason = _effective(db, record, policy, approval)
        approval["effective_status"] = status
        approval["stale_reason"] = reason
        # Fingerprint is derived internal integrity information; it is not a
        # token and need not be exposed to clients.
        del approval["fingerprint"]
    return {
        "record_id": record_id, "record_version": record["version"], "policy_version": policy["version"],
        "cab_required": _gate(record, policy)["cab_required"], "missing_fields": _missing_fields(record, policy),
        "approval": approval,
    }


def request_approval(db, record_id, record_version, actor):
    actor = _actor(actor)
    record_version = _version(record_version)
    with E.write_transaction(db):
        record = E.get(db, record_id)
        if record["status"] != "review" or record["version"] != record_version:
            raise ValueError("CAB requests require the current review version")
        policy = get_policy(db)
        if not _gate(record, policy)["cab_required"]:
            raise ValueError("CAB is not configured for this module")
        missing = _missing_fields(record, policy)
        if missing:
            raise ValueError("Policy evidence missing: " + ", ".join(missing))
        _engine_gate(db, record)
        latest = approval_status(db, record_id)["approval"]
        if latest and latest["effective_status"] != "stale":
            raise ValueError("A CAB request already exists for this exact review; revise rejected work before resubmitting")
        db.execute(
            """INSERT INTO cab_requests(record_id,record_version,policy_version,fingerprint,requested_by,
               requested_at,quorum,status,version) VALUES(?,?,?,?,?,?,?,'pending',?)""",
            (record_id, record_version, policy["version"], _fingerprint(db, record), actor,
             E.iso(E.now()), policy["policy"]["cab_quorum"], latest["version"] + 1 if latest else 1),
        )
        E.log(db, record_id, "cab_request", f"CAB review requested by {actor} for version {record_version}")
        return approval_status(db, record_id)


def decide_approval(db, record_id, record_version, approval_version, decision, note, actor):
    actor = _actor(actor)
    record_version = _version(record_version)
    approval_version = _version(approval_version)
    note = E.string(note, 1000, True)
    if decision not in ("approve", "reject"):
        raise ValueError("CAB decision must be approve or reject")
    with E.write_transaction(db):
        record = E.get(db, record_id)
        if record["status"] != "review" or record["version"] != record_version:
            raise ValueError("CAB vote requires the current review version")
        latest = approval_status(db, record_id)["approval"]
        if latest is None or latest["effective_status"] != "pending":
            raise ValueError("No current pending CAB request")
        if approval_version != latest["version"]:
            raise ValueError("Stale CAB version; refresh")
        if actor == latest["requested_by"]:
            raise ValueError("Requester cannot review their own CAB request")
        if decision == "approve":
            policy = get_policy(db)
            missing = _missing_fields(record, policy)
            if missing:
                raise ValueError("Policy evidence missing: " + ", ".join(missing))
            _engine_gate(db, record)
        try:
            db.execute("INSERT INTO cab_votes VALUES (?,?,?,?,?)",
                       (latest["id"], actor, decision, note, E.iso(E.now())))
        except sqlite3.IntegrityError as exc:
            raise ValueError("Reviewer already voted") from exc
        approvals = db.execute(
            "SELECT COUNT(*) FROM cab_votes WHERE request_id=? AND decision='approve'", (latest["id"],)
        ).fetchone()[0]
        status = "rejected" if decision == "reject" else "approved" if approvals >= latest["quorum"] else "pending"
        cur = db.execute("UPDATE cab_requests SET status=?,version=version+1 WHERE id=? AND version=?",
                         (status, latest["id"], latest["version"]))
        if cur.rowcount != 1:
            raise ValueError("Stale CAB version; refresh")
        E.log(db, record_id, "cab_vote", f"CAB vote {decision} by {actor}; resulting state {status}")
        return approval_status(db, record_id)


def assert_transition(db, record_id, target, version):
    """Check protected policy. Caller must hold the writer lock through mutation."""
    record = E.get(db, record_id)
    if _version(version) != record["version"]:
        raise ValueError("Stale record version; refresh")
    if target not in ("approved", "in_progress"):
        return
    policy = get_policy(db)
    missing = _missing_fields(record, policy)
    if missing:
        raise ValueError("Policy evidence missing: " + ", ".join(missing))
    if _gate(record, policy)["cab_required"]:
        approval = approval_status(db, record_id)["approval"]
        expected_state = "review" if target == "approved" else "approved"
        if record["status"] != expected_state or approval is None or approval["effective_status"] != "approved":
            raise ValueError("Current CAB approval required; return to review for a changed or reopened record")


def protected_transition(db, record_id, target, version, note, actor):
    """Atomically evaluate protected gates and execute the original engine transition."""
    actor = _actor(actor)
    with E.write_transaction(db):
        assert_transition(db, record_id, target, version)
        record = E.transition(db, record_id, target, version, note)
        E.log(db, record_id, "protected_transition", f"Authenticated transition to {target} by {actor}")
        return record


def _normalized_identity(value):
    return unicodedata.normalize("NFC", value.strip()).casefold()


def _identity(record):
    kind = record["kind"]
    fields = record["fields"]
    if kind == "asset":
        value = fields.get("Asset tag", "")
        if not value:
            return None
        return (kind, _normalized_identity(value))
    if kind == "ci":
        # Environment distinguishes homonymous instances; title and CI class
        # are not asserted as globally unique identifiers outside this import.
        return (kind, _normalized_identity(record["title"]), _normalized_identity(fields.get("Environment", "")))
    return (kind, _normalized_identity(record["title"]))


def _import_parse(payload):
    _object(payload, {"records"}, {"links"})
    if len(_json(payload).encode("utf-8")) > MAX_IMPORT_BYTES:
        raise ValueError("Import exceeds size limit")
    records = payload["records"]
    links = payload.get("links", [])
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_IMPORT_RECORDS:
        raise ValueError("Import must contain one to 100 records")
    if not isinstance(links, list) or len(links) > MAX_IMPORT_LINKS:
        raise ValueError("Import supports at most 300 links")
    normalized_records, normalized_links = [], []
    references = set()
    for row in records:
        _object(row, {"ref", "kind", "title", "owner", "fields"}, {"description", "priority"})
        ref = E.string(row["ref"], 64, True)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,63}", ref) or ref in references:
            raise ValueError("Invalid or duplicate import reference")
        references.add(ref)
        if not isinstance(row["kind"], str) or row["kind"] not in CMDB_KINDS:
            raise ValueError("Only asset, CI and service records may be imported")
        record = E.normal({key: value for key, value in row.items() if key != "ref"})
        required = E.MODULES[record["kind"]][1].split("|")
        if not record["owner"] or any(not record["fields"].get(name, "").strip() for name in required):
            raise ValueError(f"Incomplete CMDB evidence for reference {ref}")
        normalized_records.append({"ref": ref, **record})
    existing_pairs = set()
    for row in links:
        _object(row, {"source", "target", "relation"})
        for key in ("source", "target"):
            value = row[key]
            if isinstance(value, str):
                if value not in references:
                    raise ValueError("Unknown import link reference")
            else:
                E.record_id(value)
        source, target = row["source"], row["target"]
        relation = row["relation"]
        if not isinstance(relation, str) or relation not in CMDB_RELATIONS:
            raise ValueError("Unsupported CMDB relation")
        if source == target or (type(source) is int and type(target) is int):
            raise ValueError("Import links must join distinct records, including at least one new record")
        pair = (source, target, relation)
        if pair in existing_pairs:
            raise ValueError("Duplicate import link")
        existing_pairs.add(pair)
        normalized_links.append(dict(row))
    return {"records": normalized_records, "links": normalized_links}


def _import_check(db, normalized):
    existing = {record["id"]: record for record in E.list_records(db)}
    known = defaultdict(list)
    for rid, record in existing.items():
        if record["kind"] in CMDB_KINDS and (identity := _identity(record)) is not None:
            known[identity].append(str(rid))
    errors, warnings = [], []
    for record in normalized["records"]:
        identity = _identity(record)
        if known[identity]:
            errors.append(f"Import reference {record['ref']} has a matching CMDB identity in {', '.join(known[identity])}")
        known[identity].append(record["ref"])
    links = E.links(db)
    # Build declared dependency adjacency. New cycles are blocked, existing
    # unrelated cycles are not repaired or treated as proof of import failure.
    adjacency = defaultdict(set)
    for edge in links:
        if edge["relation"] == "depends_on":
            adjacency[edge["source"]].add(edge["target"])
    for link in normalized["links"]:
        for key in ("source", "target"):
            item = link[key]
            if type(item) is int and (item not in existing or existing[item]["kind"] not in CMDB_KINDS):
                errors.append(f"Import link endpoint {item} does not reference an existing CMDB record")
        if link["relation"] == "depends_on":
            adjacency[link["source"]].add(link["target"])
    for link in normalized["links"]:
        if link["relation"] != "depends_on":
            continue
        source, target = link["source"], link["target"]
        stack, seen = [target], set()
        while stack:
            current = stack.pop()
            if current == source:
                errors.append(f"Import creates a dependency cycle through {source} and {target}")
                break
            if current in seen:
                continue
            seen.add(current)
            stack.extend(adjacency[current] - seen)
    referenced = {
        endpoint for link in normalized["links"] for endpoint in (link["source"], link["target"])
        if isinstance(endpoint, str)
    }
    for record in normalized["records"]:
        if record["ref"] not in referenced:
            warnings.append(f"Import record {record['ref']} has no declared relationship")
    # Bind preview to all record versions and links: a conservative stale
    # preview policy, ensuring no intervening CMDB or graph mutations.
    digest = _digest({"payload": normalized, "versions": sorted((i,r["version"]) for i,r in existing.items()), "links": links})
    return errors, warnings, digest


def _preview_result(normalized, errors, warnings, digest):
    return {"ready": not errors, "errors": errors, "warnings": warnings,
            "preview_digest": digest if not errors else None,
            "summary": {"records": len(normalized["records"]), "links": len(normalized["links"])}}


def preview_cmdb_import(db, payload):
    """Validate synthetic JSON without mutation; caller may use a read snapshot."""
    normalized = _import_parse(payload)
    return _preview_result(normalized, *_import_check(db, normalized))


def commit_cmdb_import(db, payload, preview_digest, actor):
    actor = _actor(actor)
    if not isinstance(preview_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", preview_digest):
        raise ValueError("A valid preview digest is required")
    normalized = _import_parse(payload)
    with E.write_transaction(db):
        errors, warnings, digest = _import_check(db, normalized)
        if errors:
            raise ValueError("Import has validation errors; regenerate preview")
        if not hmac.compare_digest(preview_digest, digest):
            raise ValueError("Import preview changed; regenerate preview")
        ids = {}
        for row in normalized["records"]:
            ref = row["ref"]
            new = E.save(db, {key: value for key, value in row.items() if key != "ref"})
            ids[ref] = new["id"]
        for link in normalized["links"]:
            source, target = link["source"], link["target"]
            if isinstance(source, str):
                source = ids[source]
            if isinstance(target, str):
                target = ids[target]
            E.link(db, source, target, link["relation"])
        E.log(db, None, "cmdb_import", f"CMDB import by {actor}: {len(ids)} records, {len(normalized['links'])} links")
        return {"record_ids": ids, "summary": {"records": len(ids), "links": len(normalized["links"])},
                "warnings": warnings}


def validate_plugin_manifest(manifest):
    """Accept only a declarative data manifest for documented read-only scopes.

    No plugin is loaded, fetched, registered, called or granted capabilities by
    this validator. Callers must not treat successful validation as authorization.
    """
    _object(manifest, {"id", "name", "version", "capabilities"}, {"description"})
    plugin_id = E.string(manifest["id"], 64, True)
    version = E.string(manifest["version"], 32, True)
    if not re.fullmatch(r"[a-z][a-z0-9.-]{0,63}", plugin_id):
        raise ValueError("Invalid plugin ID format")
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError("Plugin version must contain three numeric components")
    caps = manifest["capabilities"]
    if (not isinstance(caps, list) or not 1 <= len(caps) <= len(PLUGIN_CAPABILITIES)
            or any(not isinstance(cap, str) or cap not in PLUGIN_CAPABILITIES for cap in caps)
            or len(set(caps)) != len(caps)):
        raise ValueError("Unsupported or duplicate declared capability")
    return {"valid": True, "manifest": {
        "id": plugin_id, "name": E.string(manifest["name"], 120, True), "version": version,
        "capabilities": sorted(caps), "description": E.string(manifest.get("description", ""), 1000),
    }, "notice": "Manifest checked only; no plugin execution, registration, or permission grant."}

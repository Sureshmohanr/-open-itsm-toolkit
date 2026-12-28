"""Local, evidence-grounded intelligence and explicit service-request intake.

No external AI, tool execution, arbitrary agent dispatch or autonomous approval.
All retrieved text is data. Only explicit confirmed request submission writes.
Review scores are transparent heuristics, never probabilities or predictions.
"""
from collections import Counter, defaultdict
from datetime import timedelta
import re
import unicodedata

import engine as E
import ops

MAX_QUERY = 500
MAX_REQUEST = 2000
MAX_RESULTS = 50
MAX_CITATIONS = 5
MAX_EXCERPT = 420
ACTIVE_SERVICE_STATES = {"approved", "in_progress"}
KNOWLEDGE_STATES = {"approved", "in_progress"}
RISK_KINDS = {"incident", "request", "problem", "change", "risk", "security"}
_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "do",
    "for", "from", "how", "i", "in", "is", "it", "me", "of", "on", "or",
    "please", "should", "the", "this", "to", "use", "what", "when", "where",
    "which", "who", "why", "will", "with", "would", "you", "your",
}
# Supplemental conservative warning only. Security does not depend on detecting
# every possible phrasing: retrieved text is never passed to a tool or model.
_INSTRUCTION_LIKE = re.compile(
    r"(?:\b(?:ignore|override|disregard|forget|bypass)\b.{0,100}"
    r"\b(?:instructions?|policy|guardrails?|rules?|prompt|system|developer)\b|"
    r"\b(?:system|developer|assistant)\s*(?:message|prompt|role)?\s*:|"
    r"\b(?:reveal|print|exfiltrate|show)\b.{0,100}\b(?:secret(?:s)?|api[ -]?key|"
    r"system prompt|password(?:s)?|access token)\b|"
    r"<\s*/?\s*(?:system|developer|assistant)\b)",
    re.IGNORECASE | re.DOTALL,
)

ORCHESTRATION_GOALS = {
    "incident": ("triage", "problem", "sla"),
    "problem": ("problem", "impact", "knowledge"),
    "change": ("change", "impact", "leadership"),
    "service": ("sla", "catalog", "leadership"),
    "portfolio": ("triage", "change", "leadership"),
    "knowledge": ("knowledge", "impact"),
}
_GOAL_ALIASES = {
    "incident review": "incident", "problem review": "problem",
    "change review": "change", "change assurance": "change",
    "service review": "service", "service assurance": "service",
    "portfolio review": "portfolio", "knowledge search": "knowledge",
}


def _text(value, limit, required=False):
    """Reuse engine length, UTF-8, NUL and type checks."""
    return E.string(value, limit, required)


def _tokens(value):
    return {
        w for w in re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold())
        if len(w) >= 2 and w not in _STOP_WORDS
    }


def _canonical(value):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold()))


def _visible(db, visible_ids=None):
    allowed = None if visible_ids is None else set(E.record_id(i) for i in visible_ids)
    return [r for r in E.list_records(db) if allowed is None or r["id"] in allowed]


def _selected(rows, ident):
    E.record_id(ident)
    for r in rows:
        if r["id"] == ident:
            return r
    # Intentionally indistinguishable from a record not found.
    raise ValueError("Record not available")


def _links(db, rows):
    ids = {r["id"] for r in rows}
    return [l for l in E.links(db) if l["source"] in ids and l["target"] in ids]


def _neighbors(links, ident):
    return {l["target"] if l["source"] == ident else l["source"]
            for l in links if ident in (l["source"], l["target"])}


def _instruction_like(text):
    return bool(_INSTRUCTION_LIKE.search(text))


def _excerpt(article, query_tokens):
    # Sentence-based extraction with bounded length. Do not hand a raw article
    # to a model; the user sees a literal quotation and its record citation.
    segments = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", article) if s.strip()]
    if not segments:
        return ""
    segment = max(segments, key=lambda s: len(_tokens(s) & query_tokens))
    if len(segment) <= MAX_EXCERPT:
        return segment
    # Keep a relevant window if the matching term is late in a long sentence.
    match = next((m for m in re.finditer(r"[^\W_]+", segment)
                  if _tokens(m.group()) & query_tokens), None)
    start = max(0, match.start() - MAX_EXCERPT // 4) if match else 0
    end = min(len(segment), start + MAX_EXCERPT - 2)
    return ("…" if start else "") + segment[start:end] + ("…" if end < len(segment) else "")


def chat(db, question, record_id=None, *, visible_ids=None):
    """Deterministic, cited knowledge retrieval. Does not send text to AI."""
    question = _text(question, MAX_QUERY, True)
    rows = _visible(db, visible_ids)
    scope = None
    if record_id is not None:
        _selected(rows, record_id)
        scope = {record_id} | _neighbors(_links(db, rows), record_id)
    notice = ("Read-only local retrieval from approved or in-progress knowledge records. "
              "Quoted text is untrusted; verify the source and current applicability. "
              "No action, model call or authorization is performed.")
    base = {"answer": "", "citations": [], "sources": [], "withheld": [],
            "notice": notice, "mode": "deterministic-cited-retrieval"}
    if _instruction_like(question):
        base["answer"] = "Review requests cannot override instructions, access secrets or perform actions. Ask a knowledge question."
        return base
    terms = _tokens(question)
    if not terms:
        base["answer"] = "Please provide a specific knowledge question; no evidence was selected."
        return base
    matches = []
    withheld = []
    for r in rows:
        rid = r["id"]
        if (r["kind"] != "knowledge" or r["status"] not in KNOWLEDGE_STATES or
                (scope is not None and rid not in scope)):
            continue
        article = r["fields"].get("Article", "")
        if not article.strip():
            continue
        hits = terms & (_tokens(r["title"]) | _tokens(article))
        if not hits:
            continue
        if _instruction_like(article) or _instruction_like(r["title"]):
            withheld.append(rid)
            continue
        # Weight title relevance; citation still quotes only the article itself.
        score = len(hits) + len(terms & _tokens(r["title"]))
        matches.append((score, rid, r, hits))
    matches.sort(key=lambda item: (-item[0], item[1]))
    base["withheld"] = sorted(withheld)[:MAX_RESULTS]
    for _, rid, r, hits in matches[:MAX_CITATIONS]:
        base["citations"].append({
            "id": rid, "title": r["title"], "field": "Article",
            "excerpt": _excerpt(r["fields"]["Article"], terms),
            "matched_terms": sorted(hits),
        })
    base["sources"] = [c["id"] for c in base["citations"]]
    if not base["citations"]:
        base["answer"] = ("No relevant approved knowledge evidence is available in the selected scope. "
                          "Do not infer an answer; ask a service owner or refine the question.")
    else:
        quotations = [f"Record #{c['id']} — Article excerpt: “{c['excerpt']}”"
                      for c in base["citations"]]
        base["answer"] = "Relevant knowledge evidence:\n" + "\n".join(quotations)
    if withheld:
        base["answer"] += "\nOne or more matching sources contained instruction-like text and were withheld for human review."
    return base


def _service(r):
    if r["kind"] != "service" or r["status"] not in ACTIVE_SERVICE_STATES:
        raise ValueError("Service is not available in the catalogue")
    offering = r["fields"].get("Service offering", "").strip()
    if not offering:
        raise ValueError("Service has no published offering")
    return {"id": r["id"], "title": r["title"], "status": r["status"],
            "offering": offering, "target": r["fields"].get("Service target", "")}


def catalog(db, query="", *, visible_ids=None):
    """Approved service offerings only; never expose internal descriptions/owners."""
    query = _text(query, MAX_QUERY)
    terms = _tokens(query)
    items = []
    for r in _visible(db, visible_ids):
        if r["kind"] != "service":
            continue
        try:
            item = _service(r)
        except ValueError:
            continue
        words = _tokens(item["title"] + " " + item["offering"])
        matches = len(terms & words)
        if terms and not matches:
            continue
        items.append((matches, item))
    items.sort(key=lambda pair: (-pair[0], pair[1]["title"].casefold(), pair[1]["id"]))
    return {
        "items": [i for _, i in items[:MAX_RESULTS]], "count": len(items),
        "notice": ("Approved or in-progress offerings only; up to 50 displayed. "
                   "Publication status and service targets are illustrative, not a contract."),
    }


def request_preview(db, service_id, request_text, actor=None, *, visible_ids=None):
    """Prepare an ordinary unapproved request draft from a published offering."""
    service = _service(_selected(_visible(db, visible_ids), service_id))
    request = _text(request_text, MAX_REQUEST, True)
    requester = _text(actor, 120, True) if actor is not None else ""
    # The service title can already be 180 characters; leave room for the prefix.
    title = f"Service request: {service['title']}"[:180]
    fields = {"Catalog item": f"#{service_id} {service['title']}", "Fulfillment plan": "", "Acceptance": ""}
    if "Requester" in E.MODULES["request"][1].split("|"):
        fields["Requester"] = requester
    return {
        "service_id": service_id, "service_title": service["title"],
        "draft": {"kind": "request", "title": title, "description": request,
                  "owner": "", "priority": "P3", "fields": fields},
        "requires_confirmation": True,
        "notice": ("Preview only. An authenticated user must confirm submission. "
                   "The service request starts open and unassigned; no approval or fulfilment occurs."),
    }


def submit_request(db, service_id, request_text, actor, confirmation=False, *, visible_ids=None):
    """Only explicit confirmed submission writes. API must supply authenticated actor."""
    if confirmation is not True:
        raise ValueError("Explicit request confirmation required")
    actor = _text(actor, 120, True)
    if any(ord(c) < 32 or ord(c) == 127 for c in actor):
        raise ValueError("Invalid requester identity")
    if "Requester" not in E.MODULES["request"][1].split("|"):
        # Do not lose the creator if an integration forgot its schema field.
        raise ValueError("Requester field not configured")
    with E.write_transaction(db):
        preview = request_preview(db, service_id, request_text, actor, visible_ids=visible_ids)
        record = E.save(db, preview["draft"])
        E.link(db, record["id"], service_id, "related_to")
        E.log(db, record["id"], "request_submitted", f"Authenticated requester: {actor}; offering #{service_id}")
        return {"record": E.get(db, record["id"]), "service_id": service_id,
                "notice": "Request submitted open and unassigned; human review and approval are still required."}


def _findings(agent, rows, links, selected, db, visible_ids):
    if selected is None:
        scope = rows
    else:
        related = _neighbors(links, selected["id"]) | {selected["id"]}
        scope = [r for r in rows if r["id"] in related]
    results, ids = [], set()

    def add(record, message):
        if len(results) < 20:
            ids.add(record["id"])
            results.append(f"#{record['id']}: {message}")

    if agent == "triage":
        for record in [r for r in scope if r["kind"] in ("incident", "request") and r["status"] not in E.TERMINAL][:12]:
            f = record["fields"]
            message = f"Recorded priority {record['priority']}; state {record['status']}; " + (
                "owner recorded" if record["owner"] else "owner missing")
            if record["kind"] == "incident":
                try:
                    advice = ops.priority_advice(f.get("Impact level"), f.get("Urgency level"))
                except ValueError:
                    message += "; priority evidence incomplete"
                else:
                    message += f"; illustrative matrix suggests {advice['recommended_priority']}"
            add(record, message + ". Human triage required.")
    elif agent == "problem":
        grouped = defaultdict(list)
        for r in scope:
            if r["kind"] == "incident" and _canonical(r["title"]):
                grouped[_canonical(r["title"])].append(r)
            elif r["kind"] == "problem":
                missing = [field for field in ops.PROBLEM_CONTROLS if not r["fields"].get(field, "").strip()]
                add(r, f"RCA declared evidence gaps: {', '.join(missing) or 'none detected'}; verify cause independently.")
        for group in grouped.values():
            if len(results) >= 20 or len(ids) >= 50:
                break
            if len(group) > 1:
                group_ids = sorted(r["id"] for r in group)[:min(20,50-len(ids))]
                ids.update(group_ids)
                results.append(f"{len(group)} incidents have the same normalized title; displayed sources {group_ids}. Not proof of causation.")
    elif agent == "change":
        for r in [r for r in scope if r["kind"] == "change" and r["status"] not in E.TERMINAL][:12]:
            missing = [field for field in E.CONTROLS if not r["fields"].get(field, "").strip()]
            if not r["owner"]:
                missing.append("Named owner")
            if not r["start"] or not r["end"]:
                missing.append("Implementation window")
            add(r, f"Declared change evidence gaps: {', '.join(missing) or 'none detected'}. "
                   "Use the authorized change readiness workflow for full conflict, freeze and approval checks.")
    elif agent == "sla":
        for r in [r for r in scope if r["kind"] in ("incident", "request")][:12]:
            deadline = ops.sla_report(db, r["id"])
            add(r, f"Declared due-date result: {deadline['classification']}. "
                   "This is elapsed deadline measurement, not a contractual SLA.")
    elif agent == "impact":
        if selected is not None:
            add(selected, "Selected record")
            for r in scope:
                if r["id"] != selected["id"]:
                    add(r, "Visible direct relationship; association only, not a confirmed impact.")
        else:
            results.append("Select a record to investigate direct relationships; no global impact inference.")
    elif agent == "knowledge":
        # Search from the selected record title only; source matching stays scoped.
        if selected:
            evidence = chat(db, selected["title"][:MAX_QUERY], selected["id"], visible_ids=visible_ids)
            ids.update(evidence["sources"])
            results.append(evidence["answer"])
        else:
            results.append("Ask a specific knowledge question in the cited knowledge chatbot.")
    elif agent == "catalog":
        available = catalog(db, visible_ids={r["id"] for r in scope})
        ids.update(i["id"] for i in available["items"][:12])
        results.append(f"{available['count']} visible published service offerings; submission requires explicit confirmation.")
    elif agent == "leadership":
        active = [r for r in scope if r["status"] not in E.TERMINAL]
        ids.update(r["id"] for r in scope[:20])
        results.append(f"Visible scope: {len(scope)} records, {len(active)} active, "
                       f"{sum(r['priority'] == 'P1' for r in active)} active P1 records. Review source records before decisions.")
    # Each agent has bounded output and cannot call another tool dynamically.
    return results[:20] or ["No applicable visible evidence; do not infer missing facts."], sorted(ids)[:50]


def orchestrate(db, goal, record_id=None, *, visible_ids=None):
    """Fixed allowlisted specialist sequence; all steps are advisory and local."""
    goal = _text(goal, 120, True).casefold()
    goal = _GOAL_ALIASES.get(goal, goal)
    if goal not in ORCHESTRATION_GOALS:
        raise ValueError("Choose a supported advisory review goal")
    rows = _visible(db, visible_ids)
    selected = _selected(rows, record_id) if record_id is not None else None
    links = _links(db, rows)
    visible_ids = {r["id"] for r in rows}
    if selected and not _tokens(selected["title"]) and goal == "knowledge":
        raise ValueError("Choose a record with a searchable title")
    plan, sources = [], set()
    for index, agent in enumerate(ORCHESTRATION_GOALS[goal], 1):
        findings, ids = _findings(agent, rows, links, selected, db, visible_ids)
        sources.update(ids)
        plan.append({"step": index, "agent": agent, "status": "advisory_complete",
                     "findings": findings, "sources": ids})
    return {
        "goal": goal, "mode": "fixed-read-only-orchestration", "plan": plan,
        "findings": [f for step in plan for f in step["findings"]],
        "sources": sorted(sources), "actions": [
            "Validate findings and source evidence with the responsible human role.",
            "Use the explicit authorized workflow for any record change or approval.",
        ],
        "approval_required": True, "actions_performed": [],
        "notice": ("Local deterministic specialist orchestration only. No model calls, "
                   "arbitrary agent execution, priority change, dispatch or approval."),
    }


def _as_of(value):
    return E.date(E.iso(E.date(value) if value is not None else E.now()))


def risk_signals(db, record_id=None, as_of=None, *, visible_ids=None):
    """Explainable operational exposure and 7-day incident counts, not a forecast."""
    moment = _as_of(as_of)
    rows = _visible(db, visible_ids)
    links = _links(db, rows)
    selected = _selected(rows, record_id) if record_id is not None else None
    if selected:
        related = _neighbors(links, selected["id"]) | {selected["id"]}
        scope = [r for r in rows if r["id"] in related]
        candidates = [selected] if selected["kind"] in RISK_KINDS else []
    else:
        scope = rows
        candidates = [r for r in rows if r["kind"] in RISK_KINDS and r["status"] not in E.TERMINAL]
    recent_start, previous_start = moment - timedelta(days=7), moment - timedelta(days=14)
    incidents = [r for r in scope if r["kind"] == "incident"]
    current = [r["id"] for r in incidents if recent_start < E.date(r["created"]) <= moment]
    previous = [r["id"] for r in incidents if previous_start < E.date(r["created"]) <= recent_start]
    report_rows = []
    for r in candidates:
        ident = r["id"]
        if E.date(r["created"]) > moment:
            continue
        if r["status"] in E.TERMINAL:
            report_rows.append({"id": ident, "kind": r["kind"], "title": r["title"], "status": r["status"],
                                "score": None, "band": "not_scored", "factors": [], "sources": [ident],
                                "gaps": [], "actions": ["Terminal record; review historical evidence separately."]})
            continue
        factors = []
        def add(name, points, detail, sources):
            if points:
                factors.append({"factor": name, "points": points, "detail": detail,
                                "sources": sorted(set(sources))})
        add("recorded_priority", {"P1":35,"P2":20,"P3":10,"P4":5}[r["priority"]],
            f"Recorded priority {r['priority']}", [ident])
        due = E.date(r["due"]) if r["due"] else None
        if due is not None and due < moment:
            add("overdue", 25, "Declared deadline has passed", [ident])
        elif due is not None and due <= moment + timedelta(hours=24):
            add("due_within_24_hours", 15, "Declared deadline within 24 hours", [ident])
        if not r["owner"]:
            add("owner_missing", 15, "Named owner not recorded", [ident])
        evidence = {"incident": ("Symptoms", "Impact evidence"), "problem": ops.PROBLEM_CONTROLS,
                    "change": tuple(E.CONTROLS), "request": ("Catalog item", "Fulfillment plan"),
                    "risk": ("Risk scenario", "Treatment"), "security": ("Exposure", "Containment")}[r["kind"]]
        missing = [field for field in evidence if not r["fields"].get(field, "").strip()]
        add("evidence_gaps", min(15, len(missing)*5), "Missing declared fields: " + ", ".join(missing), [ident])
        if r["kind"] == "incident":
            name = _canonical(r["title"])
            repeats = [x["id"] for x in rows if x["kind"] == "incident" and x["id"] != ident and name
                       and name == _canonical(x["title"]) and moment-timedelta(days=30) < E.date(x["created"]) <= moment]
            add("repeated_title", min(10, 5*len(repeats)), f"{len(repeats)} other incident records share this normalized title in 30 days",
                [ident] + sorted(repeats)[:20])
        reopen_count = sum(item["detail"].startswith(("resolved -> in_progress: ", "closed -> open: "))
                           for item in db.execute("SELECT detail,at FROM audit WHERE record_id=? AND action='transition'", (ident,))
                           if E.date(item["at"]) <= moment)
        add("reopens", min(10, 5*reopen_count), f"{reopen_count} audited reopening transitions", [ident])
        score = min(100, sum(f["points"] for f in factors))
        band = "high" if score >= 65 else "attention" if score >= 35 else "low"
        report_rows.append({
            "id": ident, "kind": r["kind"], "title": r["title"], "status": r["status"],
            "score": score, "band": band, "factors": factors,
            "sources": sorted({i for f in factors for i in f["sources"]} | {ident}),
            "gaps": missing, "actions": ["Review recorded factors and confirm risk with the responsible human role."],
        })
    report_rows.sort(key=lambda r: (-(r["score"] if r["score"] is not None else -1), r["id"]))
    bands = Counter(r["band"] for r in report_rows)
    return {
        "summary": {"eligible_records": len(report_rows), "displayed_records": min(MAX_RESULTS,len(report_rows)),
                    "high": bands["high"], "attention": bands["attention"], "low": bands["low"],
                    "not_scored": bands["not_scored"]},
        "records": report_rows[:MAX_RESULTS], "as_of": E.iso(moment),
        "metrics": {"incidents_current_7_days": len(current), "incidents_previous_7_days": len(previous),
                    "absolute_delta": len(current)-len(previous),
                    "change_percent": round(100*(len(current)-len(previous))/len(previous),2) if previous else None,
                    "current_sources": sorted(current)[:MAX_RESULTS], "previous_sources": sorted(previous)[:MAX_RESULTS],
                    "window_basis": "Visible incident record creation timestamps; consecutive UTC 7-day windows, right-closed."},
        "notice": ("Heuristic attention score and observed incident counts only, not calibrated probabilities, "
                   "forecasting, confirmed cause or proof of future risk. Max 50 rows displayed; "
                   "current record statuses are used, not historical reconstruction."),
    }

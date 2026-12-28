"""ServiceOps Studio: original local-first workflow and assurance engine."""
import json
import sqlite3
import re
from datetime import datetime, timezone, timedelta
from collections import Counter, deque
from contextlib import contextmanager

MODULES = {
 "incident": ("Incident", "Symptoms|Workaround|Resolution|Impact level|Urgency level|Impact evidence|Restoration validation"),
 "request": ("Service request", "Catalog item|Fulfillment plan|Acceptance|Requester"),
 "problem": ("Problem", "Root cause|Known error|Permanent fix|RCA evidence|Corrective action owner|Effectiveness validation"),
 "change": ("Change", "Business justification|Test evidence|Implementation plan|Rollback plan|Validation plan|Recovery deadline|Review reference"),
 "release": ("Release", "Release scope|Dependency plan|Acceptance"),
 "deployment": ("Deployment", "Deployment plan|Rollback plan|Validation plan"),
 "asset": ("Asset", "Asset tag|Lifecycle stage|Location"),
 "ci": ("Configuration item", "CI class|Criticality|Environment"),
 "service": ("Service catalog", "Service offering|Service owner|Service target"),
 "knowledge": ("Knowledge", "Audience|Article|Review date"),
 "event": ("Event", "Signal|Source|Response"),
 "security": ("Security issue", "Exposure|Containment|Remediation"),
 "risk": ("Risk", "Risk scenario|Treatment|Residual risk"),
 "vendor": ("Supplier", "Supplier name|Service scope|Review date"),
 "contract": ("Contract", "Reference|Renewal date|Obligations"),
 "license": ("License", "Product|Entitlement|Renewal date"),
 "budget": ("Budget", "Currency|Planned amount|Actual amount"),
 "continuity": ("Continuity", "Recovery objective|Exercise plan|Exercise result"),
 "improvement": ("Improvement", "Baseline|Target|Measurement"),
 "project": ("Project", "Objective|Milestone|Outcome"),
 "capacity": ("Capacity and availability", "Metric|Threshold|Capacity plan"),
 "sla": ("Service level", "Service|Target hours|Measurement method"),
 "access": ("Access request", "Requested privilege|Approval reference|Expiry date"),
 "task": ("Operational task", "Work instruction|Evidence|Acceptance"),
 "freeze": ("Change freeze", "Scope|Reason|Exception authority")
}
STATES = ("open","review","approved","in_progress","resolved","closed")
NEXT = {"open":["review"], "review":["open","approved"], "approved":["review","in_progress"], "in_progress":["review","resolved"], "resolved":["in_progress","review","closed"], "closed":["open"]}
PRI = ("P1","P2","P3","P4")
CONTROLS = MODULES["change"][1].split("|")
CHANGE_OPTIONAL = ["Proposed change class","Restoration evidence","Time constraint"]
MODULES["change"] = (MODULES["change"][0], MODULES["change"][1]+"|"+"|".join(CHANGE_OPTIONAL))
AGENTS = {
 "triage":"Incident triage and prioritization",
 "change":"Change readiness and conflicts",
 "impact":"Dependency and impact exploration",
 "sla":"Service risk and due dates",
 "problem":"Recurring incident investigation",
 "knowledge":"Knowledge retrieval",
 "asset":"Asset and configuration quality",
 "leadership":"Service performance briefing",
 "security":"Security issue review",
 "improvement":"Continual improvement recommendations",
 "release":"Release and deployment readiness",
 "vendor":"Supplier and renewal oversight"
}
TERMINAL = {"resolved","closed"}
SCOPE_KINDS = {"asset","ci","service"}
RELATIONS = ("depends_on","affects","related_to","caused_by")

def record_id(value):
    if type(value) is not int or not 0 < value <= 2**63-1:
        raise ValueError("Record ID must be a positive integer")
    return value
def now(): return datetime.now(timezone.utc)
def iso(d): return d.isoformat(timespec="seconds")
def date(s):
    if not isinstance(s,str) or len(s)>40: raise ValueError("Use an ISO date-time with timezone")
    try:
        v=datetime.fromisoformat(s.replace("Z","+00:00"))
        if v.tzinfo is None: raise ValueError("Date-time must include timezone")
        return v.astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ValueError("Use a valid ISO date-time with timezone") from exc
def string(v,n,required=False):
    if not isinstance(v,str) or len(v)>n or (required and not v.strip()): raise ValueError("Invalid text")
    try: v.encode("utf-8")
    except UnicodeEncodeError as exc: raise ValueError("Invalid Unicode text") from exc
    if "\x00" in v: raise ValueError("Text cannot contain NUL")
    return v.strip()
def init(db):
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS records(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, owner TEXT NOT NULL, priority TEXT NOT NULL, status TEXT NOT NULL, fields TEXT NOT NULL, due TEXT, start TEXT, end TEXT, version INTEGER NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS links(source INTEGER NOT NULL REFERENCES records(id),target INTEGER NOT NULL REFERENCES records(id),relation TEXT NOT NULL,PRIMARY KEY(source,target,relation),CHECK(source<>target));
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, at TEXT NOT NULL, record_id INTEGER REFERENCES records(id),action TEXT NOT NULL, detail TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    """)
    db.commit()
def connect(path):
    db=sqlite3.connect(path,timeout=5)
    init(db)
    return db
@contextmanager
def write_transaction(db):
    """Reserve the SQLite writer lock before reading workflow preconditions.

    Nested writes (including demo seeding) use a savepoint so their records and
    audit entries remain atomic without committing the surrounding transaction.
    """
    nested=db.in_transaction
    if nested:
        db.execute("SAVEPOINT studio_write")
    else:
        db.execute("BEGIN IMMEDIATE")
    try:
        yield
        if nested:
            db.execute("RELEASE SAVEPOINT studio_write")
        else:
            db.commit()
    except BaseException:
        if nested:
            db.execute("ROLLBACK TO SAVEPOINT studio_write")
            db.execute("RELEASE SAVEPOINT studio_write")
        else:
            db.rollback()
        raise

def obj(r):
    out=dict(r); out["fields"]=json.loads(out["fields"]); return out
def get(db,i):
    r=db.execute("SELECT * FROM records WHERE id=?",(record_id(i),)).fetchone()
    if not r: raise ValueError("Record not found")
    return obj(r)
def list_records(db):
    return [obj(r) for r in db.execute("SELECT * FROM records ORDER BY id DESC")]
def log(db,i,action,detail):
    db.execute("INSERT INTO audit(at,record_id,action,detail) VALUES(?,?,?,?)",(iso(now()),i,action,detail))
def normal(data):
    if not isinstance(data,dict): raise ValueError("Object required")
    kind=data.get("kind")
    if not isinstance(kind,str) or kind not in MODULES: raise ValueError("Unknown module")
    fields=data.get("fields",{})
    if not isinstance(fields,dict) or set(fields)-set(MODULES[kind][1].split("|")): raise ValueError("Unknown module field")
    fields={k:string(v,2000) for k,v in fields.items()}
    d={"kind":kind,"title":string(data.get("title",""),180,True),"description":string(data.get("description",""),4000),"owner":string(data.get("owner",""),120),"priority":data.get("priority","P3"),"fields":fields}
    if d["priority"] not in PRI: raise ValueError("Invalid priority")
    for name in ("due","start","end"):
        value=data.get(name)
        d[name]=None if value is None or value=="" else iso(date(value))
    if bool(d["start"])!=bool(d["end"]) or (d["start"] and date(d["start"])>=date(d["end"])): raise ValueError("Provide a valid start and end together")
    return d
def save(db,data,i=None):
    if i is not None: record_id(i)
    d=normal(data); t=iso(now())
    vals=[d[k] for k in ("kind","title","description","owner","priority")]+[json.dumps(d["fields"],ensure_ascii=False),d["due"],d["start"],d["end"]]
    with write_transaction(db):
        if i is None:
            cur=db.execute("INSERT INTO records(kind,title,description,owner,priority,fields,due,start,end,status,version,created,updated) VALUES(?,?,?,?,?,?,?,?,?,'open',1,?,?)",[*vals,t,t]); i=cur.lastrowid; log(db,i,"create","Record created")
        else:
            old=get(db,i)
            if old["kind"]!=d["kind"]: raise ValueError("Module cannot change")
            if old["status"] not in ("open","review"): raise ValueError("Return to review before editing controlled records")
            if type(data.get("version")) is not int or data["version"]!=old["version"]: raise ValueError("Stale version; refresh")
            cur=db.execute("UPDATE records SET kind=?,title=?,description=?,owner=?,priority=?,fields=?,due=?,start=?,end=?,version=version+1,updated=? WHERE id=? AND version=?",[*vals,t,i,old["version"]])
            if cur.rowcount!=1: raise ValueError("Stale version; refresh")
            log(db,i,"edit","Record content revised")
        return get(db,i)
def links(db):
    return [dict(r) for r in db.execute("SELECT * FROM links ORDER BY source,target,relation")]
def _validate_link(db,s,t,relation):
    record_id(s); record_id(t)
    if s==t or relation not in RELATIONS: raise ValueError("Invalid link")
    a=get(db,s); b=get(db,t)
    if any(r["kind"] in ("change","freeze") and r["status"] not in ("open","review") for r in (a,b)):
        raise ValueError("Return affected change or freeze to review before modifying links")
def _touch_links(db,s,t,action,relation):
    tstamp=iso(now())
    db.execute("UPDATE records SET version=version+1,updated=? WHERE id IN (?,?)",(tstamp,s,t))
    log(db,s,action,f"{relation} #{t}")
    log(db,t,action,f"Incoming {relation} from #{s}")
def link(db,s,t,relation):
    with write_transaction(db):
        _validate_link(db,s,t,relation)
        try: db.execute("INSERT INTO links VALUES(?,?,?)",(s,t,relation))
        except sqlite3.IntegrityError as e: raise ValueError("Duplicate link") from e
        _touch_links(db,s,t,"link",relation)
def unlink(db,s,t,relation):
    with write_transaction(db):
        _validate_link(db,s,t,relation)
        cur=db.execute("DELETE FROM links WHERE source=? AND target=? AND relation=?",(s,t,relation))
        if not cur.rowcount: raise ValueError("Link not found")
        _touch_links(db,s,t,"unlink",relation)
def impact(db,i):
    get(db,i)
    # Reverse dependencies: if A depends on B, disruption at B can reach A.
    # Explicit affects edges point from cause to affected record.
    adj={}
    for l in links(db):
        s,t=l["source"],l["target"]
        if l["relation"]=="depends_on": s,t=t,s
        elif l["relation"]!="affects": continue
        adj.setdefault(s,[]).append(t)
    seen={i}; queue=deque([(i,[i])]); found=[]
    while queue:
        node,path=queue.popleft()
        for nxt in sorted(adj.get(node,[])):
            if nxt not in seen:
                seen.add(nxt); p=path+[nxt]; found.append({"id":nxt,"path":p,"title":get(db,nxt)["title"]}); queue.append((nxt,p))
    return found
def affected_scope(db,i):
    return {x["id"] for x in impact(db,i) if get(db,x["id"])["kind"] in SCOPE_KINDS}
def change_report(db,i):
    r=get(db,i)
    if r["kind"]!="change": raise ValueError("Select a change")
    missing=[c for c in CONTROLS if not r["fields"].get(c,"").strip()]
    if not r["owner"]: missing.append("Named owner")
    if not r["start"]: missing.append("Implementation window")
    deadline_valid=False
    if r["fields"].get("Recovery deadline"):
        try:
            deadline=date(r["fields"]["Recovery deadline"])
            if not r["end"] or deadline<date(r["end"]): missing.append("Recovery deadline must be at or after window end")
            else: deadline_valid=True
        except ValueError: missing.append("Recovery deadline must be timezone-aware ISO date-time")
    targets=affected_scope(db,i)
    if not targets: missing.append("At least one affected asset, CI or service linked")
    conflicts=[]
    if r["start"]:
        for other in list_records(db):
            if other["id"]==i or other["kind"]!="change" or other["status"] in TERMINAL or not other["start"]: continue
            if date(r["start"])<date(other["end"]) and date(other["start"])<date(r["end"]):
                shared=sorted(targets & affected_scope(db,other["id"]))
                if shared: conflicts.append({"id":other["id"],"shared":shared})
    freezes=[]
    if r["start"]:
        for other in list_records(db):
            if other["kind"]!="freeze" or other["status"] not in ("approved","in_progress") or not other["start"]: continue
            if date(r["start"])<date(other["end"]) and date(other["start"])<date(r["end"]):
                scoped=affected_scope(db,other["id"])
                if not scoped or scoped & targets: freezes.append(other["id"])
    proposed=r["fields"].get("Proposed change class","").lower()
    if proposed and proposed not in ("normal","standard","expedited","emergency"): missing.append("Recognized change class")
    if proposed=="emergency" and not r["fields"].get("Restoration evidence"): missing.append("Emergency restoration evidence")
    if proposed=="expedited" and not r["fields"].get("Time constraint"): missing.append("Expedited time constraint")
    if proposed=="standard" and not r["fields"].get("Review reference"): missing.append("Standard change approval reference")
    # Transparent attention score, not a calibrated probability.
    factors={"priority": {"P1":35,"P2":20,"P3":10,"P4":5}[r["priority"]], "affected_scope":min(25,len(targets)*5), "incomplete_controls":min(25,len(missing)*5), "calendar_exceptions":15 if conflicts or freezes else 0}
    total=len(CONTROLS)+3
    filled=sum(bool(r["fields"].get(c,"").strip()) for c in CONTROLS if c!="Recovery deadline")+deadline_valid+bool(r["owner"])+bool(r["start"])+bool(targets)
    return {"record":i,"coverage":round(100*filled/total),"missing":missing,"conflicts":conflicts,"affected":sorted(targets),"freeze_conflicts":freezes,"attention_score":sum(factors.values()),"attention_factors":factors,"ready":not missing and not conflicts and not freezes,"note":"Completeness only; evidence content and approval authority require human review."}
def transition(db,i,target,version,note):
    note=string(note,1000,True)
    with write_transaction(db):
        r=get(db,i)
        if type(version) is not int or version!=r["version"]: raise ValueError("Stale version; refresh")
        if target not in NEXT[r["status"]]: raise ValueError("Transition not allowed")
        if r["kind"]=="freeze" and target=="approved" and (not r["start"] or not r["owner"] or not r["fields"].get("Reason")): raise ValueError("Freeze requires window, owner, and reason")
        if r["kind"]=="change" and target in ("approved","in_progress") and not change_report(db,i)["ready"]: raise ValueError("Change assurance blockers must be resolved")
        cur=db.execute("UPDATE records SET status=?,version=version+1,updated=? WHERE id=? AND version=?",(target,iso(now()),i,version))
        if cur.rowcount!=1: raise ValueError("Stale version; refresh")
        log(db,i,"transition",f"{r['status']} -> {target}: {note}")
        return get(db,i)
def dashboard(db):
    items=list_records(db); active=[r for r in items if r["status"] not in TERMINAL]
    overdue=[r["id"] for r in active if r["due"] and date(r["due"])<now()]
    return {"total":len(items),"active":len(active),"overdue":overdue,"critical":[r["id"] for r in active if r["priority"]=="P1"],"by_kind":dict(Counter(r["kind"] for r in items)),"by_status":dict(Counter(r["status"] for r in items)),"change_blockers":[r["id"] for r in active if r["kind"]=="change" and not change_report(db,r["id"])["ready"]]}
def assistant(db,agent,query="",record=None):
    if not isinstance(agent,str) or agent not in AGENTS: raise ValueError("Unknown assistant")
    query=string(query,500); rows=list_records(db); selected=get(db,record) if record is not None else None
    active=[r for r in rows if r["status"] not in TERMINAL]; result=[]; cited=set()
    def add(r,why):
        cited.add(r["id"]); result.append(f"#{r['id']} {r['title']}: {why}")
    if agent=="change":
        for r in ([selected] if selected else [x for x in active if x["kind"]=="change"])[:20]:
            report=change_report(db,r["id"]); add(r,f"{report['coverage']}% completeness; missing: {', '.join(report['missing']) or 'none'}; conflicts: {report['conflicts'] or 'none'}; freezes: {report['freeze_conflicts'] or 'none'}; attention score: {report['attention_score']}/100. Human approval still required.")
    elif agent=="impact":
        if not selected: raise ValueError("Choose a record for impact exploration")
        add(selected,"Starting point")
        for x in impact(db,selected["id"]): add(get(db,x["id"]),f"Dependency path {x['path']}")
    elif agent in ("sla","leadership"):
        d=dashboard(db)
        if selected:
            flags=[label for key,label in (("overdue","overdue"),("critical","critical"),("change_blockers","change blockers")) if selected["id"] in d[key]]
            add(selected, f"State: {selected['status']}; priority: {selected['priority']}; flags: {', '.join(flags) or 'none'}.")
        else:
            result.append(f"Total {d['total']}; active {d['active']}; overdue {len(d['overdue'])}; critical {len(d['critical'])}; changes with blockers {len(d['change_blockers'])}.")
            for r in active:
                if r["id"] in set(d["overdue"]+d["critical"]+d["change_blockers"]): add(r,"Needs review; inspect SLA, priority and/or readiness.")
    else:
        kinds={"triage":{"incident","request","event"},"problem":{"incident","problem"},"knowledge":{"knowledge"},"asset":{"asset","ci"},"security":{"security","risk"},"improvement":{"improvement","incident","problem"},"release":{"release","deployment","change"},"vendor":{"vendor","contract","license"}}[agent]
        words=set(re.findall(r"\w+",query.casefold()))
        candidates=[r for r in rows if r["kind"] in kinds and (not selected or selected["id"]==r["id"])]
        def score(r): return sum(w in (r["title"]+" "+r["description"]+" "+json.dumps(r["fields"])).casefold() for w in words)
        candidates=sorted(candidates,key=lambda r:(-score(r),PRI.index(r["priority"]),r["id"]))
        if words: candidates=[r for r in candidates if score(r)]
        for r in candidates[:12]:
            absent=[k for k in (CONTROLS if r["kind"]=="change" else MODULES[r["kind"]][1].split("|")) if not r["fields"].get(k)]
            add(r,f"{r['priority']}, {r['status']}, owner: {r['owner'] or 'unassigned'}; incomplete fields: {', '.join(absent) or 'none'}.")
        if agent=="problem":
            repeats=Counter(r["title"].casefold() for r in candidates if r["kind"]=="incident")
            for t,n in repeats.items():
                if n>1:
                    group=[r["id"] for r in candidates if r["kind"]=="incident" and r["title"].casefold()==t]
                    cited.update(group)
                    result.append(f"Repeated exact incident title ({n}): {t}; sources: {group}")
    return {"agent":AGENTS[agent],"mode":"deterministic, read-only","findings":result or ["No matching records; do not infer missing facts."],"sources":sorted(cited),"notice":"Advisory only. No actions or approvals performed."}
def seed(db):
    # Checking the marker and inserting examples under one writer transaction
    # prevents partial or duplicate data if seeding fails or two starts overlap.
    with write_transaction(db):
        if db.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone(): return
        _seed_records(db)
        db.execute("INSERT INTO settings VALUES('seeded','yes')")
def _seed_records(db):
    def create(kind,title,priority="P3",fields=None,**kwargs):
        return save(db,{"kind":kind,"title":title,"priority":priority,"owner":"Demo Operations","description":"Fictional training example; no real customer data.","fields":fields or {},**kwargs})["id"]
    ci=create("ci","Example payment simulator",fields={"CI class":"Application","Criticality":"High","Environment":"Sandbox"})
    svc=create("service","Example customer portal",fields={"Service offering":"Sandbox web portal","Service owner":"Demo","Service target":"99% demo target"})
    link(db,svc,ci,"depends_on")
    # A synthetic published catalogue offering, not a production service.
    for target in ("review","approved"):
        transition(db,svc,target,get(db,svc)["version"],"Publish fictional catalogue offering")
    incident=create("incident","Demo portal timeout","P1",due=iso(now()-timedelta(hours=2)),fields={"Symptoms":"Synthetic request latency","Impact level":"high","Urgency level":"high"})
    link(db,incident,ci,"related_to")
    start=now()+timedelta(days=2); end=start+timedelta(hours=2)
    ch=create("change","Upgrade demo simulator","P2",start=iso(start),end=iso(end),fields={"Business justification":"Test a fictional version upgrade"})
    link(db,ch,ci,"affects")
    conflict=create("change","Concurrent simulator maintenance",start=iso(start+timedelta(minutes=30)),end=iso(end+timedelta(hours=1)))
    link(db,conflict,ci,"affects")
    knowledge=create("knowledge","Troubleshoot demo timeout",fields={"Audience":"Training users","Article":"For demo portal timeout, check the synthetic health endpoint and review mock logs."})
    for target in ("review","approved"):
        transition(db,knowledge,target,get(db,knowledge)["version"],"Publish fictional knowledge article")
    link(db,knowledge,incident,"related_to")
    problem=create("problem","Investigate recurring portal timeouts",fields={"Known error":"Demo timeout pattern"})
    link(db,problem,incident,"related_to")
    link(db,problem,ci,"related_to")
    for k,(label,_) in MODULES.items():
        if k not in {"ci","service","incident","change","knowledge","problem"}: create(k,f"Example {label.lower()}")

"""Configurable working-time targets, holidays and escalation candidates.

Fixed UTC offset calendar only (no DST). Targets are illustrative policy,
not contractual SLAs. Completed time comes from audited state transitions.
"""
import json
from datetime import datetime, timedelta, timezone, date
import engine as E

DEFAULT={"offset_minutes":480,"weekdays":[0,1,2,3,4],"start_minute":540,
         "end_minute":1080,"holidays":[],"targets":{"P1":120,"P2":480,"P3":1440,"P4":2880},
         "warning_percent":80}
KEY="business_sla_policy"

def _int(value,lo,hi):
    if type(value) is not int or not lo<=value<=hi: raise ValueError("Invalid calendar number")
    return value

def validate(policy):
    if not isinstance(policy,dict) or set(policy)!=set(DEFAULT): raise ValueError("Complete calendar policy required")
    offset=_int(policy["offset_minutes"],-720,840)
    days=policy["weekdays"]
    if not isinstance(days,list) or not days or len(days)>7 or any(type(x) is not int or not 0<=x<=6 for x in days) or len(set(days))!=len(days): raise ValueError("Choose unique weekdays 0–6")
    start=_int(policy["start_minute"],0,1439); end=_int(policy["end_minute"],1,1440)
    if end<=start: raise ValueError("Require a same-day positive work window")
    holidays=policy["holidays"]
    if not isinstance(holidays,list) or len(holidays)>366: raise ValueError("At most 366 holidays")
    clean=[]
    for h in holidays:
        if not isinstance(h,str) or len(h)!=10: raise ValueError("Invalid holiday")
        try: d=date.fromisoformat(h)
        except ValueError: raise ValueError("Invalid holiday") from None
        if d.isoformat()!=h: raise ValueError("Invalid holiday")
        clean.append(h)
    if len(set(clean))!=len(clean): raise ValueError("Duplicate holiday")
    targets=policy["targets"]
    if not isinstance(targets,dict) or set(targets)!=set(E.PRI): raise ValueError("Targets must cover P1–P4")
    return {"offset_minutes":offset,"weekdays":sorted(days),"start_minute":start,"end_minute":end,
            "holidays":sorted(clean),"targets":{k:_int(v,1,525600) for k,v in targets.items()},
            "warning_percent":_int(policy["warning_percent"],1,99)}

def get_policy(db):
    row=db.execute("SELECT value FROM settings WHERE key=?",(KEY,)).fetchone()
    return json.loads(row[0]) if row else {"version":0,"policy":validate(DEFAULT)}

def save_policy(db,policy,version,actor):
    valid=validate(policy); actor=E.string(actor,120,True)
    with E.write_transaction(db):
        current=get_policy(db)
        if type(version) is not int or version!=current["version"]: raise ValueError("Stale policy; refresh")
        result={"version":version+1,"policy":valid}
        db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(KEY,json.dumps(result)))
        E.log(db,None,"sla_policy",f"Business calendar policy v{version+1} revised by {actor}")
    return result

def working_minutes(start,end,p):
    if end<start: raise ValueError("Invalid measurement interval")
    local=timezone(timedelta(minutes=p["offset_minutes"]))
    a,b=start.astimezone(local),end.astimezone(local)
    # Bound per-record calculation: older records are unmeasurable by this edition.
    if (b.date()-a.date()).days>3660: raise ValueError("Measurement interval exceeds ten years")
    day=a.date(); total=0.0; holidays=set(p["holidays"])
    while day<=b.date():
        if day.weekday() in p["weekdays"] and day.isoformat() not in holidays:
            midnight=datetime.combine(day,datetime.min.time(),local)
            x=max(a,midnight+timedelta(minutes=p["start_minute"]))
            y=min(b,midnight+timedelta(minutes=p["end_minute"]))
            if y>x: total+=(y-x).total_seconds()/60
        if day==b.date(): break
        day+=timedelta(days=1)
    return total

def report(db,as_of=None):
    snapshot=get_policy(db); p=snapshot["policy"]; boundary=as_of or E.now()
    results=[]; counts={k:0 for k in ("met","breached","warning","active","unmeasurable")}
    for r in E.list_records(db):
        if r["kind"] not in {"incident","request"}: continue
        complete=r["status"] in E.TERMINAL
        row={"id":r["id"],"title":r["title"],"priority":r["priority"],"status":r["status"],"target_minutes":p["targets"][r["priority"]]}
        try:
            end=boundary
            if complete:
                event=db.execute("SELECT at FROM audit WHERE record_id=? AND action='transition' AND (detail LIKE 'in_progress -> resolved:%' OR detail LIKE 'resolved -> closed:%') ORDER BY id DESC LIMIT 1",(r["id"],)).fetchone()
                if not event: raise ValueError("No audited completion")
                # Closure after resolution does not extend restoration/fulfillment measurement.
                if r["status"]=="closed":
                    event=db.execute("SELECT at FROM audit WHERE record_id=? AND action='transition' AND detail LIKE 'in_progress -> resolved:%' ORDER BY id DESC LIMIT 1",(r["id"],)).fetchone() or event
                end=E.date(event[0])
            if end>boundary: raise ValueError("Future completion")
            elapsed=working_minutes(E.date(r["created"]),end,p)
            target=row["target_minutes"]
            classification=("breached" if elapsed>target else "met") if complete else ("breached" if elapsed>target else "warning" if elapsed>=target*p["warning_percent"]/100 else "active")
            row.update(elapsed_minutes=round(elapsed,2),classification=classification,escalation=not complete and classification in {"warning","breached"})
        except (ValueError,OverflowError):
            row.update(elapsed_minutes=None,classification="unmeasurable",escalation=False)
        counts[row["classification"]]+=1
        results.append(row)
    return {"policy":snapshot,"counts":counts,"records":results[:200],"eligible":len(results),"notice":"Current illustrative policy applied retrospectively; fixed UTC offset, no DST, pauses or contractual exclusions. Escalation candidates only; no notifications sent."}

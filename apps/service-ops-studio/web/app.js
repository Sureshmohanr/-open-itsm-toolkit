"use strict";
const $=id=>document.getElementById(id);
let state, page="overview", selected=null;
const el=(name,text,cls)=>{const e=document.createElement(name);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e};
const append=(parent,...nodes)=>{parent.append(...nodes);return parent};
const btn=(label,fn,cls="secondary")=>{const b=el("button",label,cls);b.type="button";b.addEventListener("click",async()=>{if(b.disabled)return;b.disabled=true;clear();try{await fn()}catch(e){error(e)}finally{b.disabled=false}});return b};
const error=e=>$("message").textContent=e.message||String(e);
const clear=()=>$("message").textContent="";
async function api(path,data){const opts=data===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-Studio-Token":state.token},body:JSON.stringify(data)};const response=await fetch(path,opts);const obj=await response.json();if(!response.ok)throw Error(obj.error||"Request failed");return obj}
async function refresh(){state=await api("/api/state");$("new").disabled=false;render()}
const panel=(title,...children)=>append(el("section",undefined,"panel"),el("h2",title),...children);
const label=(name,input)=>{input.setAttribute("aria-label",name);return append(el("label",name),input)};
const select=(values,chosen)=>{const s=el("select");for(const [v,t] of values){const o=el("option",t);o.value=v;s.append(o)}if(chosen!==undefined)s.value=chosen;return s};
const input=(value="",type="text")=>{const x=el("input");x.type=type;x.value=value;return x};
const area=(value="")=>{const x=el("textarea");x.value=value;return x};
const row=(...children)=>append(el("div",undefined,"row"),...children);
const recordName=id=>{const r=state.records.find(x=>x.id===id);return r?"#"+id+" "+r.title:"#"+id};
function go(p,id=null){clear();page=p;selected=id;render()}
function recordTable(records){if(!records.length)return el("p","No matching records.","muted");const table=el("table");const header=el("tr");for(const t of ["ID","Title","Module","Priority","State","Owner","Due (UTC)",""])header.append(el("th",t));table.append(append(el("thead"),header));const body=el("tbody");for(const r of records){const tr=el("tr");for(const v of ["#"+r.id,r.title,state.modules[r.kind][0]])tr.append(el("td",v));tr.append(append(el("td"),el("span",r.priority,r.priority==="P1"?"pill alert":"pill")),el("td",r.status),el("td",r.owner||"Unassigned"),el("td",r.due?r.due.slice(0,16).replace("T"," "):"—"),append(el("td"),btn("Open",()=>go("detail",r.id))));body.append(tr)}table.append(body);return append(el("div",undefined,"tablewrap"),table)}
function overview(){
    const m=state.metrics;
    const metrics=el("div",undefined,"metrics");
    for(const [n,v] of [["All records",m.total],["Active",m.active],["Overdue",m.overdue.length],["Critical",m.critical.length],["Blocked changes",m.change_blockers.length]])
        metrics.append(append(el("div",undefined,"tile"),el("strong",v),el("span",n)));
    const alerts=el("div");
    for(const id of [...new Set([...m.overdue,...m.critical,...m.change_blockers])])
        alerts.append(append(el("div",undefined,"bar"),el("span",recordName(id)),btn("Review",()=>go("detail",id))));
    if(!alerts.children.length)alerts.append(el("p","No active exceptions."));
    const counts=el("div",undefined,"module-grid");
    for(const [v,t] of Object.entries(state.modules))
        counts.append(btn(t[0]+" · "+(m.by_kind[v]||0),()=>go(v)));
    const next=panel("Specialist review center",el("p","Identify incident, problem, due-date, change, asset and project evidence gaps; review source records before acting."),btn("Open review center",()=>go("reviews"),"primary"));
    return append(el("div"),metrics,append(el("div",undefined,"two"),panel("Operational exceptions",alerts),next),
        panel("Records by module",counts),panel("Recent work",recordTable(state.records.slice(0,8))));
}
function listing(kind){
    const s=input();s.placeholder="Title, description, owner or record ID";s.setAttribute("aria-label","Search records");
    const f=select([["","All states"],...Object.keys(state.transitions).map(x=>[x,x])]);f.setAttribute("aria-label","Filter by state");
    const p=select([["","All priorities"],...["P1","P2","P3","P4"].map(x=>[x,x])]);p.setAttribute("aria-label","Filter by priority");
    const k=select([["","All modules"],...Object.entries(state.modules).map(([key,value])=>[key,value[0]])]);k.setAttribute("aria-label","Filter by module");
    const table=el("div"),count=el("p",undefined,"muted small");
    const matching=()=>{const q=s.value.trim().toLowerCase();return state.records.filter(r=>(kind==="all"||r.kind===kind)&&
        (kind!=="all"||!k.value||r.kind===k.value)&&(!f.value||r.status===f.value)&&(!p.value||r.priority===p.value)&&
        [r.title,r.description,r.owner,String(r.id),"#"+r.id].join(" ").toLowerCase().includes(q))};
    const show=()=>{const records=matching();count.textContent=records.length+" matching record"+(records.length===1?"":"s");table.replaceChildren(recordTable(records))};
    s.addEventListener("input",show);for(const x of [f,p,k])x.addEventListener("change",show);show();
    return panel("Records",row(s,f,p,...(kind==="all"?[k]:[]),btn("Export filtered JSON",()=>download("serviceops-records.json",matching()))),count,table);
}
function download(name,data){const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=el("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function detail(id){const r=state.records.find(x=>x.id===id);if(!r)return el("p","Record not found");const view=el("div");const details=el("div",undefined,"stack");for(const [k,v] of Object.entries({Module:state.modules[r.kind][0],Priority:r.priority,State:r.status,Owner:r.owner,Description:r.description,Due:r.due,Start:r.start,End:r.end,...r.fields}))details.append(append(el("div",undefined,"listitem"),el("strong",k),el("div",v||"Not provided","notes")));view.append(panel("#"+r.id+" · "+r.title,row(btn("Back to records",()=>go(r.kind)),...(r.status==="open"||r.status==="review"?[btn("Edit",()=>openEditor(r))]:[])),details));const target=select(state.transitions[r.status].map(x=>[x,x]));const note=input();note.placeholder="Reason / review reference";view.append(panel("State transition",label("Next state",target),label("Required rationale",note),btn("Apply transition",async()=>{await api("/api/transition",{id:r.id,target:target.value,version:r.version,note:note.value});await refresh()})));const linkList=el("div");for(const l of state.links.filter(l=>l.source===id||l.target===id)){const remove=btn("Remove link",async()=>{if(!confirm("Remove this relationship?"))return;await api("/api/unlink",l);await refresh()});linkList.append(row(el("span",recordName(l.source)+" → "+l.relation+" → "+recordName(l.target)),remove))}const to=select(state.records.filter(x=>x.id!==id).map(x=>[String(x.id),recordName(x.id)]));const relation=select(["depends_on","affects","related_to","caused_by"].map(x=>[x,x]));view.append(panel("Connected records",linkList,label("Target record",to),label("Relationship (source → target)",relation),btn("Add link",async()=>{await api("/api/link",{source:id,target:Number(to.value),relation:relation.value});await refresh()})));const result=el("div",undefined,"notes");view.append(panel("Assurance and impact",row(...(r.kind==="change"?[btn("Check readiness",async()=>{const a=await api("/api/change/"+id);result.replaceChildren(el("h3",a.ready?"Ready for human review":"Readiness blocked"),el("p",a.coverage+"% evidence completeness · Attention score "+a.attention_score+"/100"),el("p","Missing or invalid: "+(a.missing.join("; ")||"None")),el("p","Overlapping changes: "+(a.conflicts.map(x=>recordName(x.id)).join("; ")||"None")),el("p","Freeze conflicts: "+(a.freeze_conflicts.map(recordName).join("; ")||"None")),el("p",a.note,"muted"))})]:[]),btn("Trace impact",async()=>{const a=await api("/api/impact/"+id);result.textContent=a.length?a.map(x=>x.path.join(" → ")+" · "+x.title).join("\n"):"No linked impact path."}),btn("Ask adviser",()=>go("assistant",id)),...(["incident","problem","request","change","release","deployment","asset","ci","project"].includes(r.kind)?[btn("Specialist review",()=>go("reviews",id))]:[])),result));return view}
function adviser(){const a=select(Object.entries(state.agents),selected&&state.records.find(x=>x.id===selected)?.kind==="change"?"change":selected?"impact":"triage");const r=select([["","All records"],...state.records.map(x=>[String(x.id),recordName(x.id)])],selected?String(selected):"");const q=input();q.placeholder="Optional search keywords";const consent=input("","checkbox");const result=el("div",undefined,"notes");let last=null;const exportBtn=btn("Export findings",()=>{if(last)download("advisory-report.json",last)});const run=btn("Run read-only adviser",async()=>{result.textContent="Checking records…";try{last=await api("/api/assistant",{agent:a.value,record:r.value?Number(r.value):null,query:q.value,model:consent.checked,consent:consent.checked});result.textContent=[last.mode,...last.findings,"Sources: "+last.sources.map(x=>"#"+x).join(", "),last.notice,last.model_explanation?"Local model suggestion (unverified): "+last.model_explanation:"",last.model_error||""].filter(Boolean).join("\n\n")}catch(e){result.textContent="Unable to complete.";throw e}});return panel("Operations advisers",el("p","Use deterministic evidence checks without AI credentials. Local model explanation is optional and never performs a write."),label("Specialist",a),label("Record scope",r),label("Keywords (retrieval specialists)",q),...(state.local_model?[append(el("label",undefined,"check"),consent,el("span","Send advisory findings to the configured local model (synthetic data only)"))]:[el("p","Local model is disabled. Start the server with --local-model to opt in.","muted")]),row(run,exportBtn),result)}
// Generic record-scoped, read-only specialist reporting. All values are text nodes.
const reviewKinds={operations:["incident","problem","request"],governance:["change","release","deployment","project","asset","ci"]};
const displayKey=k=>String(k).replace(/_/g," ").replace(/^./,x=>x.toUpperCase());
function valueText(value){
    if(value===null||value===undefined)return "Not established";
    if(typeof value==="boolean")return value?"Yes":"No";
    if(Array.isArray(value))return value.length?value.map(valueText).join("; "):"None";
    if(typeof value==="object")return Object.entries(value).map(([k,v])=>displayKey(k)+": "+valueText(v)).join("; ");
    return String(value);
}
function reviewCenter(){
    const chosenRecord=state.records.find(r=>r.id===selected);
    const initial=chosenRecord&&reviewKinds.governance.includes(chosenRecord.kind)?"governance":"operations";
    const category=select([["operations","Service operations"],["governance","Change, asset and delivery assurance"]],initial);
    const scope=select([]),gapOnly=input("","checkbox"),filter=input();filter.placeholder="Filter findings by record title";filter.setAttribute("aria-label","Filter review findings");
    const summary=el("div",undefined,"metrics"),result=el("div"),notice=el("p",undefined,"muted"),measurements=el("div");
    let snapshot=null;
    function setScope(){
        const items=state.records.filter(r=>reviewKinds[category.value].includes(r.kind));
        scope.replaceChildren();
        for(const [v,t] of [["","All supported records"],...items.map(r=>[String(r.id),recordName(r.id)])]){
            const option=el("option",t);option.value=v;scope.append(option)
        }
        if(chosenRecord&&items.some(r=>r.id===chosenRecord.id))scope.value=String(chosenRecord.id);
        snapshot=null;summary.replaceChildren();measurements.replaceChildren();result.replaceChildren(el("p","Run a review to inspect the selected scope.","muted"));notice.textContent="";
        exportBtn.disabled=true;
    }
    function show(){
        if(!snapshot)return;
        summary.replaceChildren();
        for(const [k,v] of Object.entries(snapshot.summary||{})){
            if(v!==null&&typeof v==="object")continue;
            summary.append(append(el("div",undefined,"tile"),el("strong",valueText(v)),el("span",displayKey(k))));
        }
        notice.textContent=snapshot.notice||"Advisory findings, not an authorization.";
        measurements.replaceChildren();
        if(snapshot.metrics&&Object.keys(snapshot.metrics).length){
            const details=append(el("details",undefined,"measurements"),el("summary","Measurement definitions and rollup"));
            for(const [k,v] of Object.entries(snapshot.metrics))details.append(append(el("div",undefined,"listitem"),el("strong",displayKey(k)),el("div",valueText(v),"notes")));
            measurements.append(details);
        }
        const q=filter.value.trim().toLowerCase();
        const rows=(snapshot.records||[]).filter(r=>(!gapOnly.checked||(r.gaps||[]).length)&&(!q||[r.title,r.kind,String(r.id),"#"+r.id].join(" ").toLowerCase().includes(q)));
        result.replaceChildren();
        for(const r of rows){
            const gaps=r.gaps||[],actions=r.actions||[],sources=r.sources||[];
            const heading=row(el("h3","#"+r.id+" · "+r.title),el("span",gaps.length?gaps.length+" gap"+(gaps.length===1?"":"s"):"No declared gaps",gaps.length?"pill alert":"pill"),btn("Open record",()=>go("detail",r.id)));
            const meta=el("p",valueText(r.kind)+" · "+valueText(r.status??r.state),"muted small");
            const evidence=el("div",undefined,"review-evidence");
            for(const [k,v] of Object.entries(r)){
                if(["id","title","kind","status","state","gaps","actions","sources"].includes(k)||v===undefined)continue;
                evidence.append(append(el("div",undefined,"listitem"),el("strong",displayKey(k)),el("div",valueText(v),"notes")));
            }
            const list=(title,items,fallback)=>append(el("section"),el("h4",title),items.length?append(el("ul"),...items.map(x=>el("li",valueText(x)))):el("p",fallback,"muted"));
            const linked=el("div",undefined,"row");
            if(sources.length)for(const id of sources)if(Number.isInteger(id))linked.append(btn("#"+id,()=>go("detail",id)));
            result.append(append(el("article",undefined,"review-card"),heading,meta,
                append(el("div",undefined,"two"),list("Evidence gaps",gaps,"No gaps identified by these checks."),list("Suggested next actions",actions,"No suggested actions.")),...(evidence.children.length?[append(el("details",undefined,"measurements"),el("summary","Evidence details"),evidence)]:[]),
                ...(linked.children.length?[append(el("div"),el("strong","Source records"),linked)]:[])));
        }
        if(!rows.length)result.append(el("p","No matching records in this scope.","muted"));
    }
    const exportBtn=btn("Export review JSON",()=>{if(snapshot)download("specialist-review.json",snapshot)});exportBtn.disabled=true;
    const run=btn("Run review",async()=>{
        const chosen=category.value,record=scope.value;
        result.replaceChildren(el("p","Checking record evidence…","muted"));snapshot=null;summary.replaceChildren();measurements.replaceChildren();exportBtn.disabled=true;
        try{
            const data=await api("/api/review/"+chosen+(record?"/"+record:""));
            if(chosen!==category.value||record!==scope.value)return;
            snapshot=data;show();exportBtn.disabled=false;
        }catch(e){result.replaceChildren(el("p","Review could not be completed."));throw e}
    },"primary");
    category.addEventListener("change",setScope);
    scope.addEventListener("change",()=>{snapshot=null;summary.replaceChildren();measurements.replaceChildren();result.replaceChildren(el("p","Run a review for this record scope.","muted"));notice.textContent="";exportBtn.disabled=true});
    gapOnly.addEventListener("change",show);filter.addEventListener("input",show);setScope();
    return panel("Evidence-based specialist review",
        el("p","Inspect record-backed exceptions and recommended next steps. Reviews cannot approve changes, modify records or verify evidence authenticity."),
        append(el("div",undefined,"fieldgrid"),label("Review area",category),label("Review scope",scope)),
        row(run,exportBtn),summary,notice,measurements,row(filter,append(el("label",undefined,"check"),gapOnly,el("span","Only records with evidence gaps"))),result);
}
function calendar(){const d=el("div");const items=state.records.filter(r=>["change","freeze","release","deployment"].includes(r.kind)&&r.start).sort((a,b)=>a.start.localeCompare(b.start));for(const r of items)d.append(append(el("div",undefined,"bar"),append(el("div"),el("strong",r.title),el("div",r.start+" → "+r.end+" · "+r.status,"small muted")),btn("Open",()=>go("detail",r.id))));if(!items.length)d.append(el("p","No scheduled windows."));return panel("Scheduled windows (UTC)",el("p","Approved freezes and overlapping changes are checked by the readiness engine. Add windows when creating or editing eligible records."),d)}
function audit(){const d=el("div");for(const a of state.audit)d.append(append(el("div",undefined,"listitem"),el("strong",a.at+" · "+a.action+" · #"+a.record_id),el("div",a.detail,"notes")));return panel("Recent audit events (last 200)",el("p","Local operational history, not a tamper-proof evidence store.","muted"),btn("Export events",()=>download("studio-audit.json",state.audit)),d)}
function render(){const nav=$("nav");nav.replaceChildren();for(const [k,t] of [["overview","Overview"],["all","All records"],["assistant","Advisers"],["reviews","Review center"],["calendar","Change calendar"],["audit","Audit history"],...Object.entries(state.modules).map(([k,v])=>[k,v[0]])]){const b=btn(t,()=>go(k),page===k?"active":"");if(page===k)b.setAttribute("aria-current","page");nav.append(b)}$("heading").textContent=page==="detail"?"Record workspace":page==="overview"?"Operations overview":page==="all"?"All records":page==="assistant"?"Decision support":page==="reviews"?"Specialist reviews":page==="audit"?"Audit history":page==="calendar"?"Change calendar":state.modules[page][0];$("view").replaceChildren(page==="overview"?overview():page==="detail"?detail(selected):page==="assistant"?adviser():page==="reviews"?reviewCenter():page==="audit"?audit():page==="calendar"?calendar():listing(page))}
function openEditor(r=null){const container=$("fields");const kind=select(Object.entries(state.modules).map(([k,v])=>[k,v[0]]),r?r.kind:state.modules[page]?page:"incident");kind.disabled=!!r;const title=input(r?.title||"");title.required=true;title.maxLength=180;const owner=input(r?.owner||"");owner.maxLength=120;const priority=select(["P1","P2","P3","P4"].map(x=>[x,x]),r?.priority||"P3");const description=area(r?.description||"");description.maxLength=4000;const due=input(r?.due||"");const start=input(r?.start||"");const end=input(r?.end||"");const custom=el("div");const map=new Map();const draw=()=>{custom.replaceChildren();map.clear();for(const k of state.modules[kind.value][1].split("|")){const value=r?.fields[k]||"";const levels=[["","Not declared"],["high","High"],["medium","Medium"],["low","Low"]];if(value&&!levels.some(([v])=>v===value))levels.push([value,value+" (existing)"]);const x=["Impact level","Urgency level"].includes(k)?select(levels,value):area(value);x.maxLength=2000;map.set(k,x);custom.append(label(k,x))}};kind.addEventListener("change",draw);draw();container.replaceChildren(label("Module",kind),label("Title",title),append(el("div",undefined,"fieldgrid"),label("Owner",owner),label("Priority",priority)),label("Description",description),el("p","Optional time fields: ISO date-time with timezone, e.g. 2027-01-15T10:00:00+08:00.","small muted"),label("Due date-time",due),append(el("div",undefined,"fieldgrid"),label("Window start",start),label("Window end",end)),custom);$("formtitle").textContent=r?"Edit record":"Create record";$("editor").onsubmit=async ev=>{ev.preventDefault();clear();const submit=$("editor").querySelector("button[type=submit]");if(submit.disabled)return;submit.disabled=true;try{const data={kind:kind.value,title:title.value,owner:owner.value,priority:priority.value,description:description.value,due:due.value,start:start.value,end:end.value,fields:Object.fromEntries([...map].map(([k,v])=>[k,v.value]))};if(r){data.id=r.id;data.version=r.version}const saved=await api(r?"/api/edit":"/api/record",data);$("dialog").close();page="detail";selected=saved.id;await refresh()}catch(e){error(e);alert(e.message)}finally{submit.disabled=false}};$("dialog").showModal()}
$("new").disabled=true;$("new").addEventListener("click",()=>{if(state)openEditor()});$("cancel").addEventListener("click",()=>$("dialog").close());refresh().catch(error);

import unittest, io, json, threading, urllib.request
from datetime import timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import Mock
import engine as E
import app

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.db=E.connect(Path(self.tmp.name)/"test.db")
    def tearDown(self): self.db.close(); self.tmp.cleanup()
    def make(self,k="incident",**kw): return E.save(self.db,{"kind":k,"title":"Demo",**kw})
    def test_all_modules(self):
        for k in E.MODULES:
            r=self.make(k); self.assertEqual(r["kind"],k); self.assertEqual(r["status"],"open")
        self.assertEqual(len(E.list_records(self.db)),25)
    def test_roundtrip_unicode(self):
        r=self.make(title="試験 – demo"); self.assertEqual(E.get(self.db,r["id"])["title"],"試験 – demo")
    def test_invalid_module(self):
        with self.assertRaises(ValueError): self.make("bad")
    def test_unknown_field(self):
        with self.assertRaises(ValueError): self.make(fields={"fake":"x"})
    def test_short_title(self):
        with self.assertRaises(ValueError): self.make(title=" ")
    def test_priority(self):
        with self.assertRaises(ValueError): self.make(priority="P9")
    def test_date_requires_tz(self):
        with self.assertRaises(ValueError): self.make(due="2027-03-01T10:00:00")
    def test_window_order(self):
        with self.assertRaises(ValueError): self.make(start="2027-01-01T11:00:00Z",end="2027-01-01T10:00:00Z")
    def test_window_pair(self):
        with self.assertRaises(ValueError): self.make(start="2027-01-01T11:00:00Z")
    def test_sql_injection_text(self):
        title="'); DROP TABLE records;--"; r=self.make(title=title); self.assertEqual(E.get(self.db,r["id"])["title"],title)
    def test_version_and_edit(self):
        r=self.make(); updated=E.save(self.db,{**r,"title":"Updated"},r["id"]); self.assertEqual(updated["version"],2)
        with self.assertRaises(ValueError): E.save(self.db,r,r["id"])
    def test_transition_requires_note(self):
        r=self.make()
        with self.assertRaises(ValueError): E.transition(self.db,r["id"],"review",1,"")
    def test_transition_sequence(self):
        r=self.make()
        with self.assertRaises(ValueError): E.transition(self.db,r["id"],"closed",1,"reason")
        for target in ["review","approved","in_progress","resolved","closed"]:
            r=E.transition(self.db,r["id"],target,r["version"],"demo reviewer")
        self.assertEqual(r["status"],"closed"); self.assertEqual(len(list(self.db.execute("SELECT * FROM audit"))),6)
    def test_protected_edit(self):
        r=self.make(); r=E.transition(self.db,r["id"],"review",1,"reason"); r=E.transition(self.db,r["id"],"approved",2,"reason")
        with self.assertRaises(ValueError): E.save(self.db,r,r["id"])
    def test_change_missing_blocks(self):
        r=self.make("change"); r=E.transition(self.db,r["id"],"review",1,"reason")
        self.assertFalse(E.change_report(self.db,r["id"])["ready"])
        with self.assertRaises(ValueError): E.transition(self.db,r["id"],"approved",2,"reason")
    def complete(self,ci,**kwargs):
        start=E.now()+timedelta(days=3); end=start+timedelta(hours=2)
        fields={x:"Demo reference" for x in E.CONTROLS}; fields["Recovery deadline"]=E.iso(end+timedelta(hours=1))
        r=self.make("change",owner="Demo",fields=fields,start=E.iso(start),end=E.iso(end),**kwargs)
        E.link(self.db,r["id"],ci,"affects");return r
    def test_complete_change(self):
        ci=self.make("ci"); r=self.complete(ci["id"]); rep=E.change_report(self.db,r["id"]);self.assertTrue(rep["ready"]);self.assertEqual(rep["coverage"],100)
        r=E.transition(self.db,r["id"],"review",1,"reason");E.transition(self.db,r["id"],"approved",2,"reason")
    def test_conflict_blocks(self):
        ci=self.make("ci"); a=self.complete(ci["id"]);b=self.complete(ci["id"])
        self.assertEqual(E.change_report(self.db,a["id"])["conflicts"][0]["id"],b["id"])
    def test_distinct_targets_no_conflict(self):
        a=self.complete(self.make("ci")["id"]); self.complete(self.make("ci")["id"]);self.assertTrue(E.change_report(self.db,a["id"])["ready"])
    def test_approved_freeze_blocks_change(self):
        ci=self.make("ci"); ch=self.complete(ci["id"])
        freeze=self.make("freeze",owner="Demo",start=ch["start"],end=ch["end"],fields={"Reason":"Maintenance blackout"})
        freeze=E.transition(self.db,freeze["id"],"review",1,"review")
        E.transition(self.db,freeze["id"],"approved",2,"approve demo freeze")
        rep=E.change_report(self.db,ch["id"]);self.assertFalse(rep["ready"]);self.assertEqual(rep["freeze_conflicts"],[freeze["id"]])
    def test_emergency_requires_restoration_evidence(self):
        ci=self.make("ci"); ch=self.complete(ci["id"]);ch["fields"]["Proposed change class"]="emergency"
        ch=E.save(self.db,ch,ch["id"]);self.assertIn("Emergency restoration evidence",E.change_report(self.db,ch["id"])["missing"])
    def test_impact_cycles(self):
        a=self.make("ci")["id"];b=self.make("service")["id"];c=self.make("change")["id"]
        E.link(self.db,c,a,"affects");E.link(self.db,b,a,"depends_on");E.link(self.db,b,c,"affects")
        self.assertEqual([x["id"] for x in E.impact(self.db,c)],[a,b])
    def test_duplicate_and_self_link(self):
        a=self.make()["id"];b=self.make()["id"];E.link(self.db,a,b,"related_to")
        with self.assertRaises(ValueError): E.link(self.db,a,b,"related_to")
        with self.assertRaises(ValueError): E.link(self.db,a,a,"related_to")
    def test_overdue_and_critical(self):
        r=self.make(priority="P1",due=E.iso(E.now()-timedelta(hours=1)))
        self.assertIn(r["id"],E.dashboard(self.db)["overdue"]);self.assertIn(r["id"],E.dashboard(self.db)["critical"])
    def test_seed_once(self):
        E.seed(self.db); n=len(E.list_records(self.db)); E.seed(self.db);self.assertEqual(n,len(E.list_records(self.db)));self.assertGreaterEqual(n,24)
    def test_all_advisers_read_only(self):
        E.seed(self.db); before=len(list(self.db.execute("SELECT * FROM audit")))
        for agent in E.AGENTS:
            r=E.assistant(self.db,agent,record=1 if agent=="impact" else None);self.assertTrue(r["findings"]);self.assertIn("read-only",r["mode"])
        self.assertEqual(before,len(list(self.db.execute("SELECT * FROM audit"))))
    def test_missing_query(self):
        self.make("knowledge",title="Demo")
        self.assertEqual(E.assistant(self.db,"knowledge","unmatched")["sources"],[])
    def test_optional_local_adapter_mock(self):
        opener=Mock(); response=io.BytesIO(b'{"message":{"content":"Demo suggestion"}}'); opener.open.return_value=response
        self.assertEqual(app.explain_local("demo",{"findings":["test"]},opener),"Demo suggestion")
        req=opener.open.call_args.args[0]; self.assertEqual(req.full_url,"http://127.0.0.1:11434/api/chat")

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        # Server and database live in the same thread.
        ready=threading.Event()
        def run():
            db=E.connect(Path(self.tmp.name)/"http.db");self.server=app.make_server(db,0);ready.set();self.server.serve_forever();self.server.server_close();db.close()
        self.thread=threading.Thread(target=run,daemon=True);self.thread.start();self.assertTrue(ready.wait(5))
        self.base=f"http://127.0.0.1:{self.server.server_port}";self.token=self.request("/api/state")[1]["token"]
    def tearDown(self): self.server.shutdown();self.thread.join(5);self.tmp.cleanup()
    def request(self,path,data=None,headers=None):
        req=urllib.request.Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers=headers or {})
        try: res=urllib.request.urlopen(req,timeout=5)
        except urllib.error.HTTPError as e: res=e
        with res:
            raw=res.read();return res.status,json.loads(raw) if res.headers.get_content_type()=="application/json" else raw,res.headers
    def post(self,p,data,**headers):return self.request(p,data,{"Content-Type":"application/json","X-Studio-Token":self.token,**headers})
    def test_http_record_and_state(self):
        status,r,_=self.post("/api/record",{"kind":"incident","title":"HTTP demo"});self.assertEqual(status,200);self.assertEqual(self.request("/api/state")[1]["records"][0]["id"],r["id"])
    def test_bad_token(self): self.assertEqual(self.post("/api/record",{},**{"X-Studio-Token":"bad"})[0],403)
    def test_foreign_origin(self): self.assertEqual(self.post("/api/record",{},Origin="https://example.invalid")[0],403)
    def test_bad_host(self): self.assertEqual(self.request("/api/state",headers={"Host":"example.invalid"})[0],403)
    def test_static_whitelist(self): self.assertEqual(self.request("/engine.py")[0],404);self.assertEqual(self.request("/../engine.py")[0],404)
    def test_security_headers(self):
        status,_,h=self.request("/");self.assertEqual(status,200);self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"]);self.assertEqual(h["X-Content-Type-Options"],"nosniff")
    def test_model_disabled(self):self.assertEqual(self.post("/api/assistant",{"agent":"triage","model":True,"consent":True})[0],400)
    def test_invalid_json_structure(self):self.assertEqual(self.post("/api/record",[])[0],400)
    def test_body_limit(self):self.assertEqual(self.post("/api/record",{"description":"x"*70000})[0],400)
    def test_no_audit_mutation_on_adviser(self):
        self.post("/api/record",{"kind":"incident","title":"Demo"});before=len(self.request("/api/state")[1]["audit"]); self.post("/api/assistant",{"agent":"triage"});self.assertEqual(len(self.request("/api/state")[1]["audit"]),before)
if __name__=="__main__": unittest.main(verbosity=2)

"""Integration tests joining the actual HTTP API and both specialist modules."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import app
import engine as E

class ReviewApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        ready=threading.Event()
        def runner():
            db=E.connect(Path(self.temp.name)/"test.db")
            self.server=app.make_server(db,0)
            ready.set()
            self.server.serve_forever()
            self.server.server_close()
            db.close()
        self.thread=threading.Thread(target=runner,daemon=True)
        self.thread.start()
        self.assertTrue(ready.wait(5))
        self.base=f"http://127.0.0.1:{self.server.server_port}"
        self.token=self.req("/api/state")[1]["token"]
    def tearDown(self):
        self.server.shutdown()
        self.thread.join(5)
        self.temp.cleanup()
    def req(self,path,data=None,headers=None):
        headers=headers or {}
        if data is not None:
            headers={**headers,"Content-Type":"application/json","X-Studio-Token":self.token}
        req=Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers=headers)
        try: res=urlopen(req,timeout=5)
        except HTTPError as exc: res=exc
        with res: return res.status,json.loads(res.read())
    def create(self,kind,title,**kw):
        status,data=self.req("/api/record",{"kind":kind,"title":title,**kw})
        self.assertEqual(status,200,data)
        return data
    def review(self,area,record=None):
        status,result=self.req("/api/review/"+area+("/"+str(record) if record is not None else ""))
        self.assertEqual(status,200,result)
        return result
    def test_empty_report(self):
        for area in ("operations","governance"):
            result=self.review(area)
            self.assertEqual(result["records"],[])
            self.assertTrue(result["notice"])
    def test_incident_fields_roundtrip_and_matrix(self):
        r=self.create("incident","Synthetic disruption",priority="P3",fields={"Impact level":"high","Urgency level":"high","Impact evidence":"Synthetic scenario"})
        result=self.review("operations",r["id"])["records"][0]
        self.assertEqual(result["detail"]["priority_advice"]["recommended_priority"],"P1")
        self.assertTrue(result["detail"]["priority_mismatch"])
        self.assertEqual(self.req("/api/state")[1]["records"][0]["priority"],"P3")
    def test_problem_fields_and_gap(self):
        r=self.create("problem","Synthetic recurrence",fields={"RCA evidence":"Evidence A","Corrective action owner":"Demo","Effectiveness validation":"Awaiting measurement"})
        result=self.review("operations",r["id"])["records"][0]
        self.assertTrue(result["gaps"])
        self.assertEqual(result["id"],r["id"])
    def test_both_reports_read_only(self):
        self.create("incident","Demo"); self.create("change","Demo change")
        before=self.req("/api/state")[1]
        self.review("operations");self.review("governance")
        after=self.req("/api/state")[1]
        for key in ("records","links","audit"):self.assertEqual(before[key],after[key])
    def test_wrong_record_kind(self):
        r=self.create("asset","Asset")
        self.assertEqual(self.req("/api/review/operations/"+str(r["id"]))[0],400)
        p=self.create("incident","Incident")
        self.assertEqual(self.req("/api/review/governance/"+str(p["id"]))[0],400)
    def test_scoped_governance_and_duplicate_tag(self):
        a=self.create("asset","One",fields={"Asset tag":"ABC"})
        b=self.create("asset","Two",fields={"Asset tag":"abc"})
        rows=self.review("governance",a["id"])["records"]
        self.assertEqual(len(rows),1)
        self.assertIn(b["id"],rows[0]["sources"])
        self.assertIn(b["id"],rows[0]["details"]["duplicate_asset_tag_records"])
    def test_review_route_restrictions(self):
        for path,code in [("/api/review/nope",404),("/api/review/operations/1/2",404),
                          ("/api/review/operations/0",400),("/api/review/operations/+1",400),("/api/review/operations/9999999",400)]:
            self.assertEqual(self.req(path)[0],code,path)
    def test_foreign_origin_rejected(self):
        self.assertEqual(self.req("/api/review/operations",headers={"Origin":"https://example.invalid"})[0],403)
    def test_snapshot_rolls_back_accidental_write(self):
        from unittest.mock import patch
        db=E.connect(":memory:")
        try:
            def fake_report(conn,record):
                conn.execute("INSERT INTO settings VALUES ('unexpected','bad')")
                return {"notice":"test","records":[]}
            with patch.object(app.ops,"report",fake_report):
                app.read_review(db,"operations")
            self.assertIsNone(db.execute("SELECT value FROM settings WHERE key='unexpected'").fetchone())
        finally: db.close()
    def test_no_model_or_write_method_for_reviews(self):
        self.assertEqual(self.req("/api/review/operations",{})[0],404)
    def test_new_optional_fields_in_metadata(self):
        fields=self.req("/api/state")[1]["modules"]
        self.assertIn("Impact level",fields["incident"][1])
        self.assertIn("RCA evidence",fields["problem"][1])
    def test_coherent_followup_write(self):
        self.review("operations")
        r=self.create("request","Synthetic request")
        self.assertEqual(self.review("operations",r["id"])["records"][0]["id"],r["id"])

if __name__=="__main__": unittest.main(verbosity=2)

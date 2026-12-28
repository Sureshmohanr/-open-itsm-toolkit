"""Synthetic CAB, workflow, import and manifest policy regression suite."""
import json
import sqlite3
import tempfile
import threading
import unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import engine as E
import governance_next as G


class GovernanceNextTests(unittest.TestCase):
    def setUp(self):
        self.db = E.connect(":memory:")
        G.init_governance(self.db)

    def tearDown(self):
        self.db.close()

    def make(self, kind, **data):
        return E.save(self.db, {"kind": kind, "title": "Synthetic record", "owner": "Demo", **data})

    def change(self, proposed="normal", **extra):
        start = E.now() + timedelta(days=1)
        end = start + timedelta(hours=1)
        fields = {name: "Synthetic evidence" for name in E.CONTROLS}
        fields["Recovery deadline"] = E.iso(end + timedelta(hours=1))
        if proposed:
            fields["Proposed change class"] = proposed
        fields.update(extra)
        change = self.make("change", fields=fields, start=E.iso(start), end=E.iso(end))
        ci = self.make("ci")
        E.link(self.db, change["id"], ci["id"], "affects")
        r = E.get(self.db, change["id"])
        changed = G.protected_transition(self.db, r["id"], "review", r["version"], "Review", "requester")
        return changed["id"], ci["id"]

    def request(self, cid, actor="requester"):
        rec = E.get(self.db, cid)
        return G.request_approval(self.db, cid, rec["version"], actor)["approval"]

    def vote(self, cid, approval, actor="reviewer", decision="approve"):
        rec = E.get(self.db, cid)
        return G.decide_approval(self.db, cid, rec["version"], approval["version"], decision, "Synthetic vote", actor)["approval"]

    def transition(self, cid, target):
        rec = E.get(self.db, cid)
        return G.protected_transition(self.db, cid, target, rec["version"], "Synthetic transition", "operator")

    def snapshot(self):
        result={}
        for table in ("records", "links", "audit", "governance_policy", "cab_requests", "cab_votes"):
            result[table] = [tuple(row) for row in self.db.execute("SELECT * FROM "+table+" ORDER BY rowid")]
        return result

    def test_init_is_idempotent_and_defaults(self):
        before = self.snapshot()
        G.init_governance(self.db)
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(G.get_policy(self.db)["policy"],G.DEFAULT_POLICY)

    def test_policy_version_and_audit(self):
        policy = {"cab_quorum":2,"gates":{"release":{"cab_required":True,"required_fields":["Acceptance"]}}}
        result=G.set_policy(self.db,policy,1,"Admin")
        self.assertEqual(result["version"],2)
        self.assertEqual(result["updated_by"],"admin")
        self.assertEqual(result["policy"],policy)
        with self.assertRaises(ValueError):
            G.set_policy(self.db,policy,1,"admin")
        self.assertEqual(G.get_policy(self.db),result)
        self.assertEqual(self.db.execute("SELECT action FROM audit").fetchone()[0],"governance_policy")

    def test_invalid_policy_rejected(self):
        for policy in [
            {"cab_quorum":True,"gates":{}},
            {"cab_quorum":0,"gates":{}},
            {"cab_quorum":6,"gates":{}},
            {"cab_quorum":1,"gates":{"unknown":{"cab_required":True,"required_fields":[]}}},
            {"cab_quorum":1,"gates":{"change":{"cab_required":True,"required_fields":["invented"]}}},
            {"cab_quorum":1,"gates":{"change":{"cab_required":True,"required_fields":["Test evidence","Test evidence"]}}},
            {"cab_quorum":1,"gates":{"change":{"cab_required":1,"required_fields":[]}}},
            {"cab_quorum":1,"gates":{},"execute":"ignored"},
        ]:
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                G.set_policy(self.db,policy,1,"admin")
        self.assertEqual(G.get_policy(self.db)["version"],1)

    def test_protected_change_needs_declared_class(self):
        cid,_=self.change(proposed=None)
        self.assertTrue(E.change_report(self.db,cid)["ready"])
        with self.assertRaisesRegex(ValueError,"Policy evidence"):
            self.request(cid)
        with self.assertRaisesRegex(ValueError,"Policy evidence"):
            self.transition(cid,"approved")

    def test_protected_change_requires_cab(self):
        cid,_=self.change()
        state=G.approval_status(self.db,cid)
        self.assertTrue(state["cab_required"])
        self.assertIsNone(state["approval"])
        with self.assertRaisesRegex(ValueError,"CAB"):
            self.transition(cid,"approved")
        self.assertEqual(E.get(self.db,cid)["status"],"review")

    def test_incomplete_base_engine_gates_not_bypassable(self):
        policy={"cab_quorum":1,"gates":{}}
        G.set_policy(self.db,policy,1,"admin")
        incomplete=self.make("change")
        cid=incomplete["id"]
        self.transition(cid,"review")
        with self.assertRaisesRegex(ValueError,"Change assurance"):
            self.transition(cid,"approved")

    def test_cab_normal_happy_path(self):
        cid,_=self.change()
        approval=self.request(cid)
        self.assertEqual(approval["effective_status"],"pending")
        approval=self.vote(cid,approval)
        self.assertEqual(approval["effective_status"],"approved")
        self.assertEqual(self.transition(cid,"approved")["status"],"approved")
        self.assertEqual(G.approval_status(self.db,cid)["approval"]["effective_status"],"approved")
        self.assertEqual(self.transition(cid,"in_progress")["status"],"in_progress")

    def test_self_vote_and_duplicate_request(self):
        cid,_=self.change()
        approval=self.request(cid,"Alice")
        with self.assertRaisesRegex(ValueError,"Requester"):
            self.vote(cid,approval,"ALICE")
        with self.assertRaisesRegex(ValueError,"already exists"):
            self.request(cid,"other")
        self.assertEqual(len(G.approval_status(self.db,cid)["approval"]["votes"]),0)

    def test_quorum_requires_distinct_reviewers_and_cas(self):
        policy={**G.DEFAULT_POLICY,"cab_quorum":2}
        G.set_policy(self.db,policy,1,"admin")
        cid,_=self.change()
        initial=self.request(cid)
        approval=self.vote(cid,initial,"bob")
        self.assertEqual(approval["status"],"pending")
        with self.assertRaisesRegex(ValueError,"Stale CAB"):
            self.vote(cid,initial,"charlie")
        with self.assertRaisesRegex(ValueError,"already voted"):
            self.vote(cid,approval,"BOB")
        with self.assertRaisesRegex(ValueError,"CAB"):
            self.transition(cid,"approved")
        approval=self.vote(cid,approval,"charlie")
        self.assertEqual(approval["status"],"approved")
        self.assertEqual([x["reviewer"] for x in approval["votes"]],["bob","charlie"])

    def test_rejection_requires_revise(self):
        cid,_=self.change()
        approval=self.vote(cid,self.request(cid),decision="reject")
        self.assertEqual(approval["status"],"rejected")
        with self.assertRaisesRegex(ValueError,"already exists"):
            self.request(cid)
        with self.assertRaisesRegex(ValueError,"CAB"):
            self.transition(cid,"approved")
        changed=E.get(self.db,cid)
        changed["description"]="Revised evidence"
        E.save(self.db,changed,cid)
        second=self.request(cid)
        self.assertGreater(second["version"],approval["version"])
        self.assertEqual(second["status"],"pending")

    def test_policy_change_invalidates_approval(self):
        cid,_=self.change()
        approval=self.vote(cid,self.request(cid))
        self.transition(cid,"approved")
        G.set_policy(self.db,G.DEFAULT_POLICY,1,"admin")
        self.assertEqual(G.approval_status(self.db,cid)["approval"]["effective_status"],"stale")
        with self.assertRaisesRegex(ValueError,"CAB"):
            self.transition(cid,"in_progress")

    def test_indirect_context_change_invalidates_cab_even_with_same_record_version(self):
        cid,ci=self.change()
        old=self.request(cid)
        original_version=E.get(self.db,cid)["version"]
        svc=self.make("service")
        E.link(self.db,svc["id"],ci,"depends_on")
        self.assertEqual(E.get(self.db,cid)["version"],original_version)
        self.assertEqual(G.approval_status(self.db,cid)["approval"]["effective_status"],"stale")
        second=self.request(cid)
        self.assertGreater(second["version"],old["version"])
        with self.assertRaisesRegex(ValueError,"Stale CAB"):
            self.vote(cid,old,"reviewer")
        self.assertEqual(self.vote(cid,second)["status"],"approved")

    def test_completed_cab_cannot_authorize_reopened_execution(self):
        cid,_=self.change()
        self.vote(cid,self.request(cid))
        for state in ("approved","in_progress","resolved"):
            self.transition(cid,state)
        with self.assertRaisesRegex(ValueError,"CAB"):
            self.transition(cid,"in_progress")

    def test_freeze_created_after_cab_approval_blocks_implementation(self):
        cid,_=self.change()
        self.vote(cid,self.request(cid))
        self.transition(cid,"approved")
        c=E.get(self.db,cid)
        freeze=self.make("freeze",fields={"Reason":"Synthetic freeze"},start=c["start"],end=c["end"])
        self.transition(freeze["id"],"review")
        self.transition(freeze["id"],"approved")
        with self.assertRaisesRegex(ValueError,"Change assurance"):
            self.transition(cid,"in_progress")

    def test_non_cab_gate_required_fields(self):
        policy={"cab_quorum":1,"gates":{"release":{"cab_required":False,"required_fields":["Acceptance"]}}}
        G.set_policy(self.db,policy,1,"admin")
        cid=self.make("release")["id"]
        self.transition(cid,"review")
        with self.assertRaisesRegex(ValueError,"Acceptance"):
            self.transition(cid,"approved")
        r=E.get(self.db,cid)
        r["fields"]["Acceptance"]="Synthetic approval criteria"
        E.save(self.db,r,cid)
        self.assertEqual(self.transition(cid,"approved")["status"],"approved")

    def test_approval_status_read_only(self):
        cid,_=self.change()
        self.request(cid)
        before=self.snapshot()
        self.assertEqual(json.loads(json.dumps(G.approval_status(self.db,cid))),G.approval_status(self.db,cid))
        self.assertEqual(before,self.snapshot())


class CMDBTests(unittest.TestCase):
    def setUp(self):
        self.db=E.connect(":memory:")
        G.init_governance(self.db)

    def tearDown(self):
        self.db.close()

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM records").fetchone()[0]

    def payload(self):
        return {"records":[
            {"ref":"asset1","kind":"asset","title":"Synthetic asset","owner":"Demo",
             "fields":{"Asset tag":"AS-1","Lifecycle stage":"Training","Location":"Lab"}},
            {"ref":"ci1","kind":"ci","title":"Synthetic CI","owner":"Demo",
             "fields":{"CI class":"Application","Criticality":"High","Environment":"Synthetic"}},
            {"ref":"svc1","kind":"service","title":"Synthetic service","owner":"Demo",
             "fields":{"Service offering":"Demo","Service owner":"Demo","Service target":"Mock"}},
        ],"links":[
            {"source":"ci1","target":"asset1","relation":"depends_on"},
            {"source":"svc1","target":"ci1","relation":"depends_on"},
        ]}

    def preview(self, payload):
        return G.preview_cmdb_import(self.db,payload)

    def commit(self,payload):
        preview=self.preview(payload)
        return G.commit_cmdb_import(self.db,payload,preview["preview_digest"],"Importer")

    def test_preview_read_only_and_atomic_commit(self):
        payload=self.payload()
        preview=self.preview(payload)
        self.assertTrue(preview["ready"])
        self.assertEqual(preview["summary"],{"records":3,"links":2})
        self.assertEqual(self.count(),0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0],0)
        result=self.commit(payload)
        self.assertEqual(result["summary"],preview["summary"])
        self.assertEqual(self.count(),3)
        ids=result["record_ids"]
        self.assertEqual(E.affected_scope(self.db,ids["asset1"]),{ids["ci1"],ids["svc1"]})
        self.assertEqual(self.db.execute("SELECT action FROM audit ORDER BY id DESC LIMIT 1").fetchone()[0],"cmdb_import")
        subsequent=self.preview(payload)
        self.assertFalse(subsequent["ready"])
        self.assertIsNone(subsequent["preview_digest"])

    def test_payload_mutation_and_stale_graph(self):
        payload=self.payload()
        preview=self.preview(payload)
        payload["records"][0]["title"]="Edited"
        with self.assertRaisesRegex(ValueError,"preview changed"):
            G.commit_cmdb_import(self.db,payload,preview["preview_digest"],"importer")
        self.assertEqual(self.count(),0)
        preview=self.preview(payload)
        E.save(self.db,{"kind":"ci","title":"Intervening record"})
        with self.assertRaisesRegex(ValueError,"preview changed"):
            G.commit_cmdb_import(self.db,payload,preview["preview_digest"],"importer")
        self.assertEqual(self.count(),1)

    def test_rollback_on_mid_import_failure(self):
        payload=self.payload()
        preview=self.preview(payload)
        with patch.object(E,"link",side_effect=sqlite3.OperationalError("synthetic failure")):
            with self.assertRaises(sqlite3.OperationalError):
                G.commit_cmdb_import(self.db,payload,preview["preview_digest"],"importer")
        self.assertEqual(self.count(),0)
        self.assertEqual(len(E.links(self.db)),0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0],0)

    def test_create_only_conflicts_case_and_unicode(self):
        payload=self.payload()
        payload["records"][0]["fields"]["Asset tag"]="Café"
        self.commit(payload)
        other=self.payload()
        other["records"][0]["fields"]["Asset tag"]="CAFE\u0301"
        other["records"][1]["title"]="Unique CI"
        other["records"][2]["title"]="Unique service"
        report=self.preview(other)
        self.assertFalse(report["ready"])
        self.assertIn("matching CMDB identity",report["errors"][0])

    def test_links_to_existing_cmdb_allowed(self):
        ci=E.save(self.db,{"kind":"ci","title":"Already existing"})
        payload=self.payload()
        payload["links"].append({"source":"svc1","target":ci["id"],"relation":"depends_on"})
        result=self.commit(payload)
        self.assertEqual(self.count(),4)
        self.assertIn({"source":result["record_ids"]["svc1"],"target":ci["id"],"relation":"depends_on"},E.links(self.db))

    def test_non_cmdb_and_unknown_endpoints_block(self):
        incident=E.save(self.db,{"kind":"incident","title":"Synthetic"})
        payload=self.payload()
        payload["links"].append({"source":"svc1","target":incident["id"],"relation":"depends_on"})
        self.assertFalse(self.preview(payload)["ready"])
        payload["links"][-1]["target"]=99999
        self.assertFalse(self.preview(payload)["ready"])

    def test_dependency_cycle_through_new_records_blocked(self):
        payload=self.payload()
        payload["links"].append({"source":"asset1","target":"svc1","relation":"depends_on"})
        result=self.preview(payload)
        self.assertFalse(result["ready"])
        self.assertTrue(any("cycle" in x for x in result["errors"]))

    def test_invalid_rows_and_link_shapes_rejected(self):
        def mutate(fn):
            p=self.payload();fn(p);return p
        malformed=[
            mutate(lambda p:p["records"][0].update(kind="change")),
            mutate(lambda p:p["records"][0].update(owner="")),
            mutate(lambda p:p["records"][0].update(ref="ci1")),
            mutate(lambda p:p["records"][0].update(fields={})),
            mutate(lambda p:p["records"][0].update(id=1)),
            mutate(lambda p:p["records"][0].update(ref="../unsafe")),
            mutate(lambda p:p["links"][0].update(target="unknown-ref")),
            mutate(lambda p:p["links"][0].update(target=True)),
            mutate(lambda p:p["links"][0].update(target="ci1")),
            mutate(lambda p:p["links"][0].update(relation="caused_by")),
            mutate(lambda p:p["links"].append(dict(p["links"][0]))),
            mutate(lambda p:p["links"][0].update(source=1,target=2)),
            mutate(lambda p:p["records"][0].update(description="x"*62000)),
        ]
        for payload in malformed:
            with self.subTest(payload=str(payload)[:90]),self.assertRaises(ValueError):
                self.preview(payload)
        self.assertEqual(self.count(),0)

    def test_multiple_imports_from_same_preview_rejected(self):
        payload=self.payload()
        preview=self.preview(payload)
        G.commit_cmdb_import(self.db,payload,preview["preview_digest"],"importer")
        with self.assertRaises(ValueError):
            G.commit_cmdb_import(self.db,payload,preview["preview_digest"],"importer")
        self.assertEqual(self.count(),3)

    def test_unmapped_record_warning(self):
        payload=self.payload()
        payload["links"]=[]
        preview=self.preview(payload)
        self.assertTrue(preview["ready"])
        self.assertEqual(len(preview["warnings"]),3)

    def test_manifest_allowlist_and_no_execution(self):
        result=G.validate_plugin_manifest({"id":"demo.reader","name":"Reader","version":"1.0.0",
                                         "capabilities":["reports.read","records.read"]})
        self.assertTrue(result["valid"])
        self.assertIn("no plugin execution",result["notice"])
        self.assertEqual(result["manifest"]["capabilities"],["records.read","reports.read"])

    def test_manifest_unknown_keys_write_and_duplicate_caps(self):
        base={"id":"demo.reader","name":"Reader","version":"1.0.0","capabilities":["records.read"]}
        for extra in ({"command":"run"}, {"url":"https://example.invalid"}, {"secret":"x"},
                      {"capabilities":["records.write"]}, {"capabilities":["records.read","records.read"]},
                      {"capabilities":[True]}, {"capabilities":[]}, {"version":"latest"}, {"id":"../unsafe"}):
            with self.subTest(extra=extra),self.assertRaises(ValueError):
                G.validate_plugin_manifest({**base,**extra})


class ConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"concurrency.sqlite3"
        self.db=E.connect(self.path)
        G.init_governance(self.db)

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def concurrent(self, operations):
        barrier=threading.Barrier(len(operations))
        outcomes=[]
        guard=threading.Lock()
        def worker(operation):
            db=E.connect(self.path)
            try:
                barrier.wait(timeout=5)
                try:
                    result=("ok",operation(db))
                except Exception as exc:
                    result=(type(exc).__name__,str(exc))
                with guard:
                    outcomes.append(result)
            finally:
                db.close()
        threads=[threading.Thread(target=worker,args=(op,),daemon=True) for op in operations]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
            self.assertFalse(thread.is_alive(),"Concurrent writer did not complete")
        self.assertEqual(len(outcomes),len(operations))
        return outcomes

    def test_concurrent_import_same_preview_creates_exactly_once(self):
        payload={"records":[{"ref":"asset","kind":"asset","title":"Shared fixture","owner":"Synthetic",
                             "fields":{"Asset tag":"ONE","Lifecycle stage":"Training","Location":"Mock"}}]}
        digest=G.preview_cmdb_import(self.db,payload)["preview_digest"]
        results=self.concurrent([lambda db:G.commit_cmdb_import(db,payload,digest,"importer1"),
                                 lambda db:G.commit_cmdb_import(db,payload,digest,"importer2")])
        self.assertEqual(sorted(x[0] for x in results),["ValueError","ok"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM records").fetchone()[0],1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM audit WHERE action='cmdb_import'").fetchone()[0],1)

    def test_concurrent_cab_votes_serialize_using_cas(self):
        G.set_policy(self.db,{"cab_quorum":2,"gates":{"release":{"cab_required":True,"required_fields":[]}}},1,"admin")
        r=E.save(self.db,{"kind":"release","title":"Concurrent approval fixture"})
        r=G.protected_transition(self.db,r["id"],"review",r["version"],"Synthetic review","operator")
        approval=G.request_approval(self.db,r["id"],r["version"],"requester")["approval"]
        def vote(actor):
            return lambda db:G.decide_approval(db,r["id"],r["version"],approval["version"],"approve","Synthetic vote",actor)
        outcomes=self.concurrent([vote("a"),vote("b")])
        self.assertEqual(sorted(x[0] for x in outcomes),["ValueError","ok"])
        current=G.approval_status(self.db,r["id"])["approval"]
        self.assertEqual(current["status"],"pending")
        reviewer="a" if current["votes"][0]["reviewer"]=="b" else "b"
        final=G.decide_approval(self.db,r["id"],r["version"],current["version"],"approve","Retry",reviewer)["approval"]
        self.assertEqual(final["status"],"approved")
        self.assertEqual(len(final["votes"]),2)


if __name__ == "__main__":
    unittest.main()

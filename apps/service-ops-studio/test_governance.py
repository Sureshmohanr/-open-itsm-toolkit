"""Regression tests for governance evidence and relationship review."""
import json
import unittest
from datetime import timedelta

import engine as E
import governance as G


class GovernanceTests(unittest.TestCase):
    def setUp(self):
        self.db = E.connect(":memory:")

    def tearDown(self):
        self.db.close()

    def create(self, kind, **kw):
        data = {"kind": kind, "title": "Synthetic " + kind, "owner": "Demo team"}
        data.update(kw)
        return E.save(self.db, data)["id"]

    def row(self, rid):
        result = G.report(self.db, rid)
        self.assertEqual(result["summary"]["total"], 1)
        return result["records"][0]

    def complete_change(self, declared=None, **extra):
        fields = {name: "Synthetic evidence" for name in E.CONTROLS}
        start = E.now() + timedelta(days=2)
        end = start + timedelta(hours=1)
        fields["Recovery deadline"] = E.iso(end + timedelta(hours=1))
        if declared is not None:
            fields["Proposed change class"] = declared
        fields.update(extra)
        change = self.create("change", fields=fields, start=E.iso(start), end=E.iso(end))
        ci = self.create("ci")
        E.link(self.db, change, ci, "affects")
        return change, ci

    def snapshot(self):
        return {
            "records": E.list_records(self.db),
            "links": E.links(self.db),
            "audit": [dict(r) for r in self.db.execute("SELECT * FROM audit ORDER BY id")],
        }

    def test_empty_register(self):
        self.assertEqual(G.report(self.db)["summary"]["total"], 0)
        self.assertEqual(G.report(self.db)["records"], [])

    def test_supported_kinds_only(self):
        for kind in E.MODULES:
            self.create(kind)
        report = G.report(self.db)
        self.assertEqual({r["kind"] for r in report["records"]}, set(G.KINDS))
        self.assertEqual(report["summary"]["total"], len(G.KINDS))
        self.assertEqual(report["summary"]["attention"], len(G.KINDS))

    def test_scope_validation(self):
        incident = self.create("incident")
        for value in [incident, 2000, "1", True, -1, 2.0]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                G.report(self.db, value)

    def test_class_never_inferred_from_priority(self):
        cid, _ = self.complete_change()
        row = self.row(cid)
        self.assertIsNone(row["details"]["declared_class"])
        self.assertEqual(row["details"]["class_state"], "undeclared")
        self.assertTrue(row["details"]["engine_ready"])
        self.assertTrue(any("has not been declared" in x for x in row["gaps"]))

    def test_normal_change_has_no_declared_gaps(self):
        cid, affected = self.complete_change("Normal")
        row = self.row(cid)
        self.assertEqual(row["details"]["declared_class"], "normal")
        self.assertEqual(row["details"]["engine_coverage"], 100)
        self.assertTrue(row["details"]["engine_ready"])
        self.assertEqual(row["gaps"], [])
        self.assertIn(affected, row["sources"])
        self.assertEqual(row["details"]["review_state"], "no_declared_gaps")

    def test_invalid_change_class_remains_unrecognized(self):
        cid, _ = self.complete_change("unexpected")
        row = self.row(cid)
        self.assertIsNone(row["details"]["declared_class"])
        self.assertEqual(row["details"]["class_state"], "unrecognized")
        self.assertFalse(row["details"]["engine_ready"])
        self.assertTrue(any("Recognized change class" in x for x in row["gaps"]))

    def test_emergency_without_active_incident_flags_context(self):
        cid, _ = self.complete_change("emergency", **{"Restoration evidence":"Mock recovery"})
        row = self.row(cid)
        self.assertTrue(row["details"]["engine_ready"])
        self.assertEqual(row["details"]["active_linked_incidents"], [])
        self.assertTrue(any("No active incident" in x for x in row["gaps"]))
        self.assertIn("non-incident", " ".join(row["actions"]))

    def test_emergency_with_active_incident_does_not_infer_approval(self):
        cid, _ = self.complete_change("emergency", **{"Restoration evidence":"Mock recovery"})
        inc = self.create("incident")
        E.link(self.db, cid, inc, "related_to")
        row = self.row(cid)
        self.assertEqual(row["details"]["active_linked_incidents"], [inc])
        self.assertIn(inc, row["sources"])
        self.assertEqual(row["gaps"], [])
        self.assertIn("No action or approval", G.report(self.db)["notice"])

    def test_expedited_linked_incident_prompts_class_validation(self):
        cid, _ = self.complete_change("expedited", **{"Time constraint":"Synthetic deadline"})
        inc = self.create("incident")
        E.link(self.db, inc, cid, "related_to")
        row = self.row(cid)
        self.assertEqual(row["details"]["declared_class"], "expedited")
        self.assertIn(inc, row["details"]["active_linked_incidents"])
        self.assertTrue(any("active incident" in x.lower() for x in row["gaps"]))

    def test_change_conflict_and_freeze_citations(self):
        cid, ci = self.complete_change("normal")
        change = E.get(self.db,cid)
        conflict = self.create("change", start=change["start"], end=change["end"])
        E.link(self.db, conflict, ci, "affects")
        freeze = self.create("freeze", fields={"Reason":"Synthetic blackout"}, start=change["start"], end=change["end"])
        f = E.get(self.db,freeze)
        f = E.transition(self.db,freeze,"review",f["version"],"Review")
        E.transition(self.db,freeze,"approved",f["version"],"Approve demo freeze")
        row = self.row(cid)
        self.assertEqual(row["details"]["conflicting_changes"], [conflict])
        self.assertEqual(row["details"]["freeze_conflicts"], [freeze])
        self.assertFalse(row["details"]["engine_ready"])
        self.assertTrue({ci,conflict,freeze}.issubset(row["sources"]))

    def test_project_missing_delivery_boundary_and_dependencies(self):
        project = self.create("project", owner="", fields={"Objective":"Synthetic objective"})
        row = self.row(project)
        self.assertTrue(any("delivery boundary" in x for x in row["gaps"]))
        self.assertTrue(any("No named" in x for x in row["gaps"]))
        self.assertEqual(row["details"]["declared_field_coverage"], 33)
        self.assertTrue(any("No supporting work" in x for x in row["gaps"]))

    def test_release_association_not_prerequisite(self):
        rel = self.create("release", fields={"Release scope":"demo","Dependency plan":"demo","Acceptance":"demo"})
        cid,_ = self.complete_change("normal")
        E.link(self.db,rel,cid,"related_to")
        row = self.row(rel)
        self.assertEqual(row["details"]["supporting_dependencies"], [])
        self.assertEqual(row["details"]["supporting_associations"], [cid])
        self.assertTrue(any("no explicit prerequisite" in x for x in row["gaps"]))

    def test_release_dependency_change_engine_blockers(self):
        rel = self.create("release")
        change = self.create("change")
        E.link(self.db,rel,change,"depends_on")
        row = self.row(rel)
        self.assertEqual(row["details"]["prerequisite_changes_with_engine_blockers"], [change])
        self.assertEqual(row["details"]["incomplete_prerequisites"], [change])
        self.assertIn(change, row["sources"])

    def test_deployment_prerequisite_transitive_cycle(self):
        dep = self.create("deployment")
        rel = self.create("release")
        change = self.create("change")
        E.link(self.db,dep,rel,"depends_on")
        E.link(self.db,rel,change,"depends_on")
        E.link(self.db,change,dep,"depends_on")
        row = self.row(dep)
        self.assertEqual(row["details"]["transitive_prerequisites"], [rel,change])
        self.assertTrue(any("cycle" in x.lower() for x in row["gaps"]))
        self.assertEqual(row["details"]["prerequisite_changes_with_engine_blockers"], [change])

    def test_cycle_within_reachable_prerequisites(self):
        project = self.create("project")
        release = self.create("release")
        deployment = self.create("deployment")
        E.link(self.db, project, release, "depends_on")
        E.link(self.db, release, deployment, "depends_on")
        E.link(self.db, deployment, release, "depends_on")
        row = self.row(project)
        self.assertEqual(row["details"]["example_prerequisite_cycle"], [release, deployment, release])
        self.assertEqual(row["details"]["transitive_prerequisites"], [release, deployment])

    def test_shared_prerequisite_is_not_a_cycle(self):
        project = self.create("project")
        rel_a = self.create("release")
        rel_b = self.create("release")
        task = self.create("task")
        for s, t in [(project, rel_a), (project, rel_b), (rel_a, task), (rel_b, task)]:
            E.link(self.db, s, t, "depends_on")
        row = self.row(project)
        self.assertEqual(row["details"]["example_prerequisite_cycle"], [])
        self.assertEqual(row["details"]["transitive_prerequisites"], [rel_a, rel_b, task])

    def test_change_incomplete_explicit_prerequisite_advisory(self):
        cid, ci = self.complete_change("normal")
        task = self.create("task")
        E.link(self.db, cid, task, "depends_on")
        row = self.row(cid)
        self.assertTrue(row["details"]["engine_ready"])
        self.assertEqual(row["details"]["incomplete_prerequisites"], [task])
        self.assertEqual(row["details"]["review_state"], "attention")
        self.assertTrue(any("not completed" in x for x in row["gaps"]))
        self.assertIn(task, row["sources"])

    def test_closed_prerequisite_excluded_from_outstanding(self):
        proj = self.create("project", fields={"Objective":"demo","Milestone":"demo","Outcome":"demo"}, due=E.iso(E.now()+timedelta(days=1)))
        task = self.create("task")
        E.link(self.db,proj,task,"depends_on")
        for status in ["review","approved","in_progress","resolved","closed"]:
            r=E.get(self.db,task)
            E.transition(self.db,task,status,r["version"],"Synthetic evidence")
        row = self.row(proj)
        self.assertEqual(row["details"]["incomplete_prerequisites"], [])
        self.assertEqual(row["gaps"], [])

    def test_asset_duplicate_case_and_whitespace(self):
        a = self.create("asset", fields={"Asset tag":" Demo-42 ","Location":"demo","Lifecycle stage":"In use"})
        b = self.create("asset", fields={"Asset tag":"demo-42"})
        c = self.create("asset", fields={"Asset tag":"demo42"})
        row = self.row(a)
        self.assertEqual(row["details"]["duplicate_asset_tag_records"], [b])
        self.assertIn(b, row["sources"])
        self.assertNotIn(c, row["sources"])

    def test_asset_missing_tag_not_duplicate(self):
        a = self.create("asset")
        self.create("asset")
        row = self.row(a)
        self.assertEqual(row["details"]["duplicate_asset_tag_records"], [])
        self.assertTrue(any("Asset tag" in x for x in row["gaps"]))

    def test_ci_indirect_service_path_cites_intermediaries(self):
        ci = self.create("ci", fields={"CI class":"App","Criticality":"High","Environment":"Sandbox"})
        host = self.create("ci")
        service = self.create("service")
        E.link(self.db,host,ci,"depends_on")
        E.link(self.db,service,host,"depends_on")
        row = self.row(ci)
        self.assertEqual(row["details"]["service_impact_paths"], [[ci,host,service]])
        self.assertEqual(row["gaps"], [])
        self.assertEqual(row["sources"], [ci,host,service])

    def test_ci_wrong_direction_not_inferred_as_service_impact(self):
        ci = self.create("ci")
        service = self.create("service")
        E.link(self.db,ci,service,"depends_on")
        row = self.row(ci)
        self.assertEqual(row["details"]["service_impact_paths"], [])
        self.assertTrue(any("downstream service" in x for x in row["gaps"]))

    def test_linked_association_not_impact(self):
        asset = self.create("asset", fields={"Asset tag":"unique","Location":"demo","Lifecycle stage":"In use"})
        ci = self.create("ci")
        E.link(self.db,asset,ci,"related_to")
        row = self.row(asset)
        self.assertEqual(row["details"]["service_impact_paths"], [])
        self.assertTrue(any("downstream service" in x for x in row["gaps"]))

    def test_read_only_deterministic_and_json_serializable(self):
        E.seed(self.db)
        before = self.snapshot()
        first = G.report(self.db)
        second = G.report(self.db)
        self.assertEqual(first, second)
        self.assertEqual(before, self.snapshot())
        self.assertEqual(json.loads(json.dumps(first)), first)
        self.assertTrue(all(len(r["gaps"]) == len(r["actions"]) for r in first["records"]))


if __name__ == "__main__":
    unittest.main()

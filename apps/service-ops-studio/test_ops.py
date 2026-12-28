"""Deterministic regression tests for the read-only operations analytics."""
import unittest
from unittest.mock import patch

import engine as E
import ops as O

START = "2026-01-01T00:00:00+00:00"
HALF = "2026-01-01T00:30:00+00:00"
DUE = "2026-01-01T01:00:00+00:00"
LATE = "2026-01-01T01:30:00+00:00"
AFTER = "2026-01-01T02:00:00+00:00"


class OpsTests(unittest.TestCase):
    def setUp(self):
        self.db = E.connect(":memory:")
        # The review module has no schema dependency. Patch the process-local
        # field registry for standalone tests before its optional fields are merged.
        additions = {
            "incident": ("Impact level", "Urgency level", "Impact evidence", "Restoration validation"),
            "problem": ("RCA evidence", "Corrective action owner", "Effectiveness validation"),
        }
        fields = {}
        for kind, names in additions.items():
            label, existing = E.MODULES[kind]
            fields[kind] = (label, "|".join(dict.fromkeys(existing.split("|") + list(names))))
        self.patch = patch.dict(E.MODULES, fields)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.db.close()

    def make(self, kind="incident", title="Synthetic record", **kwargs):
        with patch.object(E, "now", return_value=E.date(START)):
            return E.save(self.db, {"kind": kind, "title": title, **kwargs})

    def transition(self, record, target, when=HALF):
        current = E.get(self.db, record["id"])
        with patch.object(E, "now", return_value=E.date(when)):
            return E.transition(self.db, record["id"], target, current["version"], "Synthetic evidence")

    def restore(self, record, when=HALF):
        for target in ("review", "approved", "in_progress"):
            self.transition(record, target, START)
        return self.transition(record, "resolved", when)

    def test_all_nine_priority_cells(self):
        for i, row in enumerate((("P1","P2","P3"),("P2","P3","P4"),("P3","P4","P4")), 1):
            for u, expected in enumerate(row, 1):
                with self.subTest(i=i,u=u):
                    self.assertEqual(O.priority_advice(i,u)["recommended_priority"], expected)

    def test_priority_labels_and_major_review(self):
        report = O.priority_advice(" HIGH ", "1")
        self.assertEqual(report["impact"], "high")
        self.assertEqual(report["urgency"], "high")
        self.assertTrue(report["major_incident_candidate"])
        self.assertFalse(O.priority_advice("low","medium")["major_incident_candidate"])

    def test_priority_invalid_inputs(self):
        for bad in (True, False, 0, 4, 1.0, None, [], {}, "urgent", "4", ""):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                O.priority_advice(bad, 1)
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                O.priority_advice(1, bad)

    def test_incident_no_invented_priority(self):
        record = self.make()
        r = O.incident_report(self.db, record["id"])
        self.assertIsNone(r["priority_advice"])
        self.assertIsNone(r["priority_mismatch"])
        self.assertIn("Impact level (high, medium or low)", r["missing_evidence"])
        self.assertFalse(r["major_incident_review"])

    def test_incident_mismatch_read_only(self):
        record = self.make(owner="Demo", priority="P3", fields={
            "Symptoms":"Synthetic latency", "Impact level":"high", "Urgency level":"high",
            "Impact evidence":"Training simulation",
        })
        r = O.incident_report(self.db, record["id"])
        self.assertTrue(r["priority_mismatch"])
        self.assertTrue(r["major_incident_review"])
        self.assertTrue(r["triage_evidence_complete"])
        self.assertEqual(E.get(self.db,record["id"])["priority"],"P3")

    def test_existing_p1_requires_review_without_inputs(self):
        record = self.make(priority="P1")
        self.assertTrue(O.incident_report(self.db,record["id"])["major_incident_review"])

    def test_terminal_incident_validation_gaps(self):
        r = self.restore(self.make())
        detail = O.incident_report(self.db,r["id"])
        self.assertIn("Restoration validation",detail["missing_evidence"])
        self.assertIn("Resolution", detail["missing_evidence"])

    def test_incident_title_and_component_correlations(self):
        a = self.make(title="Demo: TIMEOUT")
        b = self.make(title="demo timeout")
        c = self.make(title="Another synthetic impact")
        d = self.make(title="Unrelated")
        p = self.make("problem")
        ci = self.make("ci")
        E.link(self.db, a["id"],ci["id"], "related_to")
        E.link(self.db, c["id"],ci["id"], "affects")
        E.link(self.db, a["id"],p["id"], "caused_by")
        detail = O.incident_report(self.db, a["id"])
        self.assertEqual(detail["linked_problems"][0]["id"],p["id"])
        cand = {item["id"]:item for item in detail["correlation_candidates"]}
        self.assertEqual(set(cand),{b["id"],c["id"]})
        self.assertNotIn(d["id"],cand)
        self.assertEqual(cand[c["id"]]["shared_components"],[ci["id"]])
        self.assertEqual(cand[b["id"]]["reasons"],["normalized exact title"])

    def test_direct_incident_link_not_duplicated_as_candidate(self):
        a,b = self.make(),self.make()
        E.link(self.db,b["id"],a["id"], "related_to")
        r = O.incident_report(self.db,a["id"])
        self.assertEqual(r["linked_incidents"][0]["relations"][0]["direction"],"incoming")
        self.assertEqual(r["candidate_count"],0)

    def test_problem_evidence_gaps(self):
        p = self.make("problem", fields={"Known error":"Synthetic issue"})
        r = O.problem_report(self.db,p["id"])
        self.assertTrue(r["known_error_recorded"])
        self.assertFalse(r["evidence_complete"])
        self.assertEqual(r["evidence_coverage"],0)
        self.assertEqual(r["linked_incident_count"],0)

    def test_proactive_problem_can_have_complete_evidence_without_incident(self):
        p = self.make("problem", owner="Demo", fields={f:"Synthetic evidence" for f in O.PROBLEM_CONTROLS})
        r = O.problem_report(self.db,p["id"])
        self.assertTrue(r["evidence_complete"])
        self.assertEqual(r["evidence_coverage"],100)
        self.assertEqual(r["linked_incidents"],[])

    def test_problem_actual_vs_candidate_relationships(self):
        p = self.make("problem")
        a, b, c, ci = self.make(),self.make(),self.make(),self.make("ci")
        E.link(self.db, a["id"],p["id"],"caused_by")
        E.link(self.db, p["id"],ci["id"],"related_to")
        E.link(self.db, b["id"],ci["id"],"related_to")
        r = O.problem_report(self.db,p["id"])
        self.assertEqual(r["linked_active_incidents"],[a["id"]])
        self.assertEqual([row["id"] for row in r["correlation_candidates"]],[b["id"]])
        self.assertNotIn(c["id"],r["linked_active_incidents"])

    def test_sla_no_declared_due(self):
        r = O.sla_report(self.db,self.make()["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"unmeasurable")
        self.assertIsNone(r["elapsed_minutes"])

    def test_sla_invalid_due_before_creation(self):
        r = O.sla_report(self.db,self.make(due="2025-12-31T23:59:00Z")["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"unmeasurable")
        self.assertIn("precedes",r["reason"])

    def test_sla_active_exact_deadline_not_overdue(self):
        record = self.make(due=DUE)
        r = O.sla_report(self.db, record["id"], as_of=DUE)
        self.assertEqual(r["classification"],"active_within_due")
        self.assertEqual(r["elapsed_minutes"],60)
        self.assertEqual(r["remaining_minutes"],0)

    def test_sla_active_overdue_counts_negative_remaining(self):
        r = O.sla_report(self.db,self.make(due=DUE)["id"],as_of=LATE)
        self.assertEqual(r["classification"],"active_overdue")
        self.assertEqual(r["remaining_minutes"],-30)

    def test_sla_completion_exact_due_met(self):
        record = self.restore(self.make(due=DUE), DUE)
        r = O.sla_report(self.db,record["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"met")
        self.assertEqual(r["completed_at"],DUE)
        self.assertEqual(r["elapsed_minutes"],60)

    def test_sla_completion_after_due_breached(self):
        record = self.restore(self.make(due=DUE), LATE)
        r = O.sla_report(self.db,record["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"breached")

    def test_sla_closure_does_not_replace_restoration_time(self):
        record = self.restore(self.make(due=DUE), HALF)
        self.transition(record,"closed",LATE)
        r = O.sla_report(self.db,record["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"met")
        self.assertEqual(r["completed_at"],HALF)

    def test_sla_reopened_record_not_terminal_observation(self):
        record = self.restore(self.make(due=DUE), HALF)
        self.transition(record,"in_progress",LATE)
        r = O.sla_report(self.db,record["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"active_overdue")
        self.assertEqual(r["reopened_count"],1)
        self.assertIsNone(r["completed_at"])

    def test_sla_reopened_restoration_uses_latest(self):
        record = self.restore(self.make(due=DUE), HALF)
        self.transition(record,"in_progress",DUE)
        self.transition(record,"resolved",LATE)
        r = O.sla_report(self.db,record["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"breached")
        self.assertEqual(r["completed_at"],LATE)
        self.assertEqual(r["reopened_count"],1)

    def test_sla_missing_audited_restoration_not_inferred(self):
        record = self.make(due=DUE)
        with self.db:
            self.db.execute("UPDATE records SET status='resolved' WHERE id=?", (record["id"],))
        r = O.sla_report(self.db,record["id"],as_of=AFTER)
        self.assertEqual(r["classification"],"unmeasurable")
        self.assertIsNone(r["completed_at"])

    def test_sla_no_historical_reconstruction(self):
        record = self.restore(self.make(due=DUE), LATE)
        with self.assertRaises(ValueError):
            O.sla_report(self.db,record["id"],as_of=HALF)
        with self.assertRaises(ValueError):
            O.sla_report(self.db,record["id"],as_of="2025-12-31T23:00:00Z")

    def test_sla_restricted_kind(self):
        record = self.make("problem",due=DUE)
        with self.assertRaises(ValueError):
            O.sla_report(self.db,record["id"],as_of=AFTER)

    def test_service_deadline_denominator(self):
        self.restore(self.make(due=DUE), HALF)
        self.restore(self.make("request",due=DUE), LATE)
        active = self.make(due=DUE)
        unknown = self.make()
        self.make("problem")
        r = O.service_report(self.db, as_of=AFTER)["deadline_measurement"]
        self.assertEqual(r["eligible_records"],4)
        self.assertEqual(r["completed_measurable"],2)
        self.assertEqual(r["attainment_percent"],50.0)
        self.assertEqual(r["active_overdue"],[active["id"]])
        self.assertEqual(r["unmeasurable"],[unknown["id"]])

    def test_service_empty_denominator_is_null(self):
        self.make(due=DUE)
        self.assertIsNone(O.service_report(self.db,as_of=AFTER)["deadline_measurement"]["attainment_percent"])

    def test_service_normalized_groups_and_priority_counts(self):
        a = self.make(title="Synthetic: Timeout",priority="P1")
        b = self.make(title="synthetic timeout")
        r = O.service_report(self.db,as_of=AFTER)
        self.assertEqual(r["active_incidents_by_priority"]["P1"],1)
        self.assertEqual(r["repeated_title_groups"][0]["records"],[a["id"],b["id"]])
        self.assertEqual(r["unassigned_active_incidents"],[a["id"],b["id"]])

    def test_common_report_scope_and_sources(self):
        a,p,ci = self.make(),self.make("problem"),self.make("ci")
        E.link(self.db,a["id"],p["id"],"caused_by")
        E.link(self.db,a["id"],ci["id"],"related_to")
        r = O.report(self.db,a["id"])
        self.assertEqual(r["summary"]["eligible_records"],1)
        self.assertEqual(r["records"][0]["sources"],sorted([a["id"],p["id"],ci["id"]]))
        self.assertIsNone(r["metrics"])

    def test_reports_no_record_or_audit_changes(self):
        a = self.make(due=DUE)
        p = self.make("problem")
        self.make("request")
        before = (E.list_records(self.db), E.links(self.db), list(self.db.execute("SELECT * FROM audit")))
        for fn, args in ((O.incident_report,(a["id"],)),(O.problem_report,(p["id"],)),
                         (O.sla_report,(a["id"],)),(O.report,()),(O.service_report,())):
            fn(self.db,*args)
        after = (E.list_records(self.db), E.links(self.db), list(self.db.execute("SELECT * FROM audit")))
        self.assertEqual(before,after)

    def test_report_display_cap_and_full_metrics(self):
        for i in range(52):
            self.make(title=f"Synthetic {i}")
        r = O.report(self.db)
        self.assertEqual(r["summary"]["eligible_records"],52)
        self.assertEqual(r["summary"]["displayed_records"],50)
        self.assertEqual(r["metrics"]["active_incidents"],52)


if __name__ == "__main__":
    unittest.main()

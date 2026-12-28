import unittest
from datetime import datetime,timezone
import engine as E
import service_levels as S
class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.db=E.connect(":memory:")
        self.p=S.validate(S.DEFAULT)
    def tearDown(self): self.db.close()
    def test_weekend_and_holiday(self):
        a=E.date("2027-01-01T17:00:00+08:00");b=E.date("2027-01-04T10:00:00+08:00")
        self.assertEqual(S.working_minutes(a,b,self.p),120)
        self.p["holidays"]=["2027-01-04"]
        self.assertEqual(S.working_minutes(a,b,self.p),60)
    def test_off_hours(self):
        self.assertEqual(S.working_minutes(E.date("2027-01-04T00:00:00+08:00"),E.date("2027-01-04T09:00:00+08:00"),self.p),0)
    def test_policy_version(self):
        self.assertEqual(S.save_policy(self.db,self.p,0,"operator")["version"],1)
        with self.assertRaises(ValueError): S.save_policy(self.db,self.p,0,"operator")
    def test_bad_calendar(self):
        for k,v in [("weekdays",[True]),("offset_minutes",999),("end_minute",100),("warning_percent",100),("holidays",["2027-02-30"])]:
            with self.subTest(k=k),self.assertRaises(ValueError): S.validate({**self.p,k:v})
    def test_active_and_breached(self):
        r=E.save(self.db,{"kind":"incident","title":"Example","priority":"P1"})
        self.db.execute("UPDATE records SET created=? WHERE id=?",("2027-01-04T09:00:00+08:00",r["id"]));self.db.commit()
        self.assertEqual(S.report(self.db,E.date("2027-01-04T10:40:00+08:00"))["records"][0]["classification"],"warning")
        self.assertEqual(S.report(self.db,E.date("2027-01-04T12:00:00+08:00"))["records"][0]["classification"],"breached")
    def test_completed_missing_evidence(self):
        r=E.save(self.db,{"kind":"request","title":"Example"})
        self.db.execute("UPDATE records SET status='closed' WHERE id=?",(r["id"],));self.db.commit()
        self.assertEqual(S.report(self.db)["counts"]["unmeasurable"],1)
    def test_unchanged_db(self):
        before=self.db.total_changes
        S.report(self.db)
        self.assertEqual(self.db.total_changes,before)
if __name__=="__main__": unittest.main()

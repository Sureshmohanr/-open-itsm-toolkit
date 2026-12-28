import unittest
from itsm_toolkit import incident_priority, change_risk, sla_met, change_success_rate

class ToolkitTests(unittest.TestCase):
    def test_priority_all_levels(self):
        expected = [["P4","P4","P3"],["P4","P3","P2"],["P3","P2","P1"]]
        for impact in range(1,4):
            for urgency in range(1,4):
                self.assertEqual(incident_priority(impact,urgency),expected[impact-1][urgency-1])
    def test_risk_boundaries(self):
        for values, result in [((1,1,1),"low"),((1,1,2),"low"),((1,1,3),"medium"),((3,2,2),"medium"),((3,3,2),"high"),((3,3,3),"high")]:
            self.assertEqual(change_risk(*values),result)
    def test_sla(self):
        self.assertTrue(sla_met(0,60))
        self.assertTrue(sla_met(60,60))
        self.assertFalse(sla_met(61,60))
    def test_success_rate(self):
        self.assertEqual(change_success_rate(8,10),80)
        self.assertEqual(change_success_rate(0,10),0)
        self.assertIsNone(change_success_rate(0,0))
    def test_bad_levels(self):
        for bad in (0,4,True,2.0,"3"):
            with self.assertRaises(ValueError): incident_priority(bad,2)
            with self.assertRaises(ValueError): change_risk(1,bad,1)
    def test_bad_durations(self):
        for pair in ((-1,60),(1,0),(float("nan"),60),(1,float("inf")),(True,60)):
            with self.assertRaises(ValueError): sla_met(*pair)
    def test_bad_counts(self):
        for pair in ((-1,4),(5,4),(0,-1),(True,2),(1.0,2)):
            with self.assertRaises(ValueError): change_success_rate(*pair)

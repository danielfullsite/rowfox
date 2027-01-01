import unittest
from lab.pilot_score import score,template

class PilotTests(unittest.TestCase):
    def setUp(self):
        self.rows=list(template())[1:]
        for r in self.rows:
            label="PASS" if int(r[3])%2 else "BLOCK"
            r[4:]=[label,label,"60" if r[2]=="rowfox" else "100","5","0","0"]

    def test_threshold(self):
        self.assertTrue(score(self.rows)["threshold_met"])
        self.rows[1][5]="PASS"
        self.assertFalse(score(self.rows)["threshold_met"])

    def test_missing_duplicate_or_abandoned(self):
        for subset in [self.rows[:-1],self.rows+[self.rows[0]]]:
            with self.assertRaises(ValueError):
                score(subset)
        self.rows[1][5]="ABANDON"
        self.assertFalse(score(self.rows)["threshold_met"])

class WindowTests(unittest.TestCase):
    def test_fixed_window(self):
        from lab.launch_score import score
        from io import StringIO
        data="observed_utc,stars\n2027-01-01T00:00:00Z,1\n2027-01-01T06:00:00Z,3001\n"
        result=score(StringIO(data))
        self.assertIsNone(result["goal_met"])
        self.assertEqual(result["observations"][-1]["needed_per_hour"],5388.89)
        self.assertTrue(score(StringIO(data+"2027-01-02T00:00:00Z,100001\n"))["goal_met"])
        self.assertFalse(score(StringIO(data+"2027-01-02T00:00:00Z,100000\n"))["goal_met"])
        with self.assertRaises(ValueError):
            score(StringIO(data+"2027-01-02T00:00:01Z,100002\n"))

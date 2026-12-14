import unittest
from scripts.audits.or_03_controlled import summarize,check_wheel,VERSIONS,FAMILIES,REPS
from scripts.audits.or_03_worker import read_probe

def fixture():
    sample=[{"pair_id":str(i),"family":family,"role":role}
        for i,(family,role) in enumerate((f,r) for f in sorted(FAMILIES) for r in ("failure","failure","control","control"))]
    rows=[{"pair_id":p["pair_id"],"version":v,"rep":rep,"status":
        "IMPORT_FAILURE" if p["role"]=="failure" and v==VERSIONS[1] else "PASS"}
        for p in sample for v in VERSIONS for rep in REPS]
    return sample,rows

class OR03Tests(unittest.TestCase):
    def test_frozen_screen(self):
        p,r=fixture();e=summarize(p,r)
        self.assertEqual(e["attempted_runs"],64)
        self.assertEqual(e["matched_failure_pairs"],8)
        self.assertEqual(e["matched_control_pairs"],8)
        self.assertTrue(e["readiness_screen"])
        self.assertFalse(e["historical_reproduction"])
    def test_metadata_conflict_not_runtime_failure(self):
        p,r=fixture()
        for v in r:
            if v["status"]=="IMPORT_FAILURE":v["status"]="DEPENDENCY_METADATA_CONFLICT"
        e=summarize(p,r);self.assertFalse(e["readiness_screen"]);self.assertEqual(e["matched_failure_pairs"],0)
    def test_inconsistent_repeats(self):
        p,r=fixture();r[2]["status"]="PASS"
        e=summarize(p,r);self.assertEqual(e["repeatable_pairs"],15);self.assertEqual(e["matched_failure_pairs"],7)
    def test_incomplete_or_duplicate(self):
        p,r=fixture()
        for bad in (r[:-1],r[:-1]+[r[0]]):
            with self.assertRaises(ValueError):summarize(p,bad)
    def test_invalid_wheel_url(self):
        w={"filename":"x-1-py3-none-any.whl","url":"https://example.com/x-1-py3-none-any.whl","sha256":"a"*64,"size":3,"package":"x","version":"1"}
        with self.assertRaises(ValueError):check_wheel(w)
        w["url"]="https://files.pythonhosted.org/test/"+w["filename"];check_wheel(w)
    def test_probe_status_marker(self):
        self.assertEqual(read_probe({"timed_out":False,"stdout":'OR03_PROBE {"status":"pass"}',"exit_code":0}),{"status":"pass"})
        self.assertIsNone(read_probe({"timed_out":False,"stdout":'OR03_PROBE {"status":"pass"}',"exit_code":1}))
        self.assertIsNone(read_probe({"timed_out":True,"stdout":'OR03_PROBE {"status":"pass"}',"exit_code":0}))

if __name__=="__main__":unittest.main()

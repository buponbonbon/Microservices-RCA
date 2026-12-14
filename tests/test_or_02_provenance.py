import unittest
from scripts.audits.or_02_provenance import audit_stages,provenance_fields,RESOLVED,select,artifact_specs

def fixture(outcome="pass"):
    stages=[]
    for n in RESOLVED:
        s={"stage":n,"exit_code":0,"timed_out":False,"stdout":"","command":[]}
        if n=="smoke_test":
            s["command"]=["<venv>/bin/python","<WORKDIR>/smoke.py"]
            s["stdout"]='{"deplab_stage": "imports_passed"}\n' if outcome!="import_failure" else ""
            if outcome=="pass":s["stdout"]+='{"deplab_smoke": "pass", "strength": "interoperability"}\n'
            else:s["exit_code"]=1
        stages.append(s)
    return {"outcome":outcome,"stages":stages,"started_at":"2026-07-19T00:00:00+00:00","runtime":{"python_version":"3.10.20"},"artifact_lock_sha256":"a"*64}

class TestOR02(unittest.TestCase):
    def test_stage_outcomes(self):
        for outcome in ("pass","import_failure","smoke_test_failure"):
            a=audit_stages(fixture(outcome))
            self.assertEqual(a["problems"],[])
            self.assertTrue(a["script_filename_only"])
            self.assertEqual(a["source_epoch"],"before_initial_public_commit")
    def test_marker_contradiction(self):
        r=fixture("import_failure")
        r["stages"][-2]["stdout"]='{"deplab_stage": "imports_passed"}'
        self.assertIn("import_marker",audit_stages(r)["problems"])
    def test_lock_and_wheel_hash_not_script(self):
        r=fixture()
        r["installed_wheel_artifacts"]=[{"sha256":"b"*64}]
        r["stages"][-2]["stdout"]+='{"smoke_script_sha256":"'+("c"*64)+'"}'
        self.assertEqual(provenance_fields(r),[])
        r["smoke_script_sha256"]="d"*64
        self.assertEqual(provenance_fields(r),["script_hash:smoke_script_sha256"])
    def test_select_controls_not_reused(self):
        f=[{"family":"a/b","from_python":10,"pair_id":str(i)} for i in range(4)]
        c=[{"family":"a/b","from_python":10,"pair_id":"c"}]
        sample=select(f,c)
        self.assertEqual([v["role"] for v in sample],["failure","control","failure"])
    def test_reject_non_pypi_url(self):
        r={"installed_wheel_artifacts":[{"url":"https://example.com/test.whl","filename":"test.whl","size":2}]}
        with self.assertRaises(ValueError):artifact_specs(r)

if __name__=="__main__":unittest.main()

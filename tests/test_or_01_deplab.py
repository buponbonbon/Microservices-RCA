import unittest
from copy import deepcopy
from scripts.audits.or_01_deplab import audit,parse,relation

def fixture(i,p,outcome="pass",transitive="1.0",sha="a"):
    env=["a==1","b==2","c=="+transitive] if outcome!="resolution_failure" else []
    return {"experiment_id":str(i),"schema_version":"1.3.0","measured":True,
        "spec":{"package_a":{"name":"a","version":"1"},"package_b":{"name":"b","version":"2"},
            "python_version":f"3.{p}","os":"linux","architecture":"x86_64"},
        "runtime":{"python_version":f"3.{p}.1","os":"linux","architecture":"x86_64","uv_version":"1"},
        "outcome":outcome,"installed_environment":env,"installed_wheel_artifacts":[
            {"package":v.split("==")[0],"version":v.split("==")[1],"sha256":sha*64} for v in env],
        "artifact_lock_sha256":"b"*64,"stages":[{"stage":"resolve","timed_out":False}]}

class TestOR01(unittest.TestCase):
    def test_paired_direction_and_wheels(self):
        rows=[fixture(1,10),fixture(2,11,"import_failure",sha="c"),fixture(3,12,"pass","2.0")]
        e,ledger=audit(rows,False)
        self.assertEqual(e["overall"]["n"],2)
        self.assertEqual(e["overall"]["forward_rate"],1)
        self.assertEqual(e["overall"]["reverse_rate"],1.0)  # One newer-version pass, one reverse failure.
        self.assertEqual(ledger[0]["closure"],"same")
        self.assertEqual(ledger[0]["wheels"],"changed")
        self.assertEqual(ledger[1]["closure"],"changed")
        self.assertEqual(e["by_closure"]["same"]["pass_to_post_failure"],1)
    def test_missing_and_ambiguous_not_matched(self):
        e,ledger=audit([fixture(1,10),fixture(2,11),fixture(3,11,"import_failure"),fixture(4,12)],False)
        self.assertEqual(len(ledger),0)
        self.assertEqual(e["ambiguous_contexts"],1)
        self.assertEqual(e["conflicting_contexts"],1)
        self.assertEqual(e["adjacency"]["ambiguous_context"],2)
    def test_resolution_is_not_post_resolution(self):
        e,ledger=audit([fixture(1,10),fixture(2,11,"resolution_failure")],False)
        self.assertEqual(e["adjacency"]["one_or_both_resolution_failures"],1)
        self.assertEqual(len(ledger),0)
    def test_invalid_pin_and_sealed_scope(self):
        x=fixture(1,10);x["installed_environment"][0]="a==9"
        with self.assertRaises(ValueError):parse(x)
        x=fixture(1,10);x["spec"]["package_a"]["name"]="boto3"
        with self.assertRaises(RuntimeError):audit([x],False)
    def test_unknown_wheels(self):
        x=fixture(1,10);x["installed_wheel_artifacts"]=[]
        self.assertIsNone(parse(x)["wheels"])
        self.assertEqual(relation(None,()),"unknown")

if __name__=="__main__":unittest.main()

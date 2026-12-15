import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scripts.audits.mm_08_telemetry import perturb
from scripts.audits.mm_08_benchmark import inspect
class Contract(unittest.TestCase):
    def setUp(self):
        self.a=1000
        t=np.arange(880,1120)
        self.d={"metric":pd.DataFrame({"time":t,**{s+"_cpu":t for s in ("a","b","c","d")}}),"logts":pd.DataFrame({"time":t,"a_log":t}),"tracets_err":pd.DataFrame(),"tracets_lat":pd.DataFrame()}
    def test_dropout(self):
        d,a=perturb(self.d,"service25",self.a,"SS")
        self.assertEqual(a["services_dropped"],1)
        self.assertEqual(a["columns_after"],3)
        self.assertEqual(len(d["metric"]),240)
        self.assertEqual(len(self.d["metric"].columns),5)
        pd.testing.assert_frame_equal(d["logts"],self.d["logts"])
    def test_gap(self):
        d,a=perturb(self.d,"burst30",self.a,"SS")
        self.assertEqual(a["rows_after"],210)
        self.assertFalse(((d["metric"].time>=1030)&(d["metric"].time<1060)).any())
    def test_cadence(self):
        d,a=perturb(self.d,"cadence5",self.a,"SS")
        self.assertEqual(a["rows_after"],48)
        self.assertTrue(((d["metric"].time-self.a)%5==0).all())
    def test_label_inventory(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"x.zip"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("SN Dataset/data/SN.fault-1.json",json.dumps({"faults":[{"name":"socialnetwork-text-service-1","fault":"cpu","start":1700000000,"duration":120}]}))
                z.writestr("SN Dataset/data/SN.1/metrics/text-service.csv","timestamp,cpu\n1700000000,1\n")
                z.writestr("SN Dataset/data/SN.1/logs/text-service.csv","timestamp,message\n1700000000,x\n")
            a=inspect(p,"SN")
            self.assertEqual(a["unique_fault_records"],1)
            self.assertEqual(a["target_services_present_in_metric_roster"],1)
            self.assertTrue(a["crc_ok"])
    def test_reject_archive_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"x.zip"
            with zipfile.ZipFile(p,"w") as z:z.writestr("../data","bad")
            with self.assertRaises(ValueError):inspect(p,"SN")
if __name__=="__main__":unittest.main()

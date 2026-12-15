import unittest
import numpy as np
import pandas as pd
from scripts.audits.mm_01b_features import canonical,metric_service,windows,times,combine,hist_delta,tokens

class MappingTests(unittest.TestCase):
    def test_exact_identity(self):
        self.assertEqual(metric_service("RE2-SS","carts-db_cpu"),"carts-db")
        self.assertEqual(metric_service("RE2-TT","ts-admin-order-service_cpu"),"ts-admin-order-service")
        self.assertEqual(metric_service("RE2-OB","frontend-external_error"),"frontend-external")
        self.assertEqual(canonical("RE2-OB","traces","frontendservice"),"frontend")
        self.assertEqual(canonical("RE2-OB","metrics","frontendservice"),"frontendservice")
        with self.assertRaises(ValueError):metric_service("RE2-OB","frontend_unrecognized")
    def test_missing_not_zero(self):
        x=combine({"metrics":{"rabbitmq":{"available":True}},"logs":{"carts":{"available":True,"pre_count":0}}})
        self.assertEqual([r["service"] for r in x],["carts","rabbitmq"])
        self.assertEqual(x[1]["modalities"]["logs"],{"available":False})
        self.assertTrue(x[0]["modalities"]["logs"]["available"])
    def test_window_boundaries(self):
        t=pd.Series([879,880,999,1000,1119,1120]);a,b=windows(t,1000)
        self.assertEqual(a.tolist(),[False,True,True,False,False,False])
        self.assertEqual(b.tolist(),[False,False,False,True,True,False])
    def test_clock_not_today(self):
        d=pd.DataFrame({"startTime":[1700000000123456],"startTimeMillis":[1700000000123]})
        self.assertAlmostEqual(times(d,"traces").iloc[0],1700000000.123456,places=5)
        d["startTimeMillis"]+=100
        with self.assertRaises(ValueError):times(d,"traces")
    def test_text_features(self):
        self.assertEqual(tokens("Network Error"),tokens("network error"))
        self.assertIsNone(hist_delta(np.array([0,0]),np.array([1,2])))
        self.assertEqual(hist_delta(np.array([1,0]),np.array([0,1])),1.0)
if __name__=="__main__":unittest.main()

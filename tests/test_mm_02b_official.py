import io
import unittest
import zipfile
from unittest.mock import patch
import pandas as pd
from scripts.audits.mm_02b_official import RangeZip,match_case,cut,coarse,summarize

class OfficialContract(unittest.TestCase):
    def test_case_match_by_anchor(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("data/torai-OB/emailservice_loss/1/inject_time.txt","1000\n")
            z.writestr("data/torai-OB/emailservice_loss/2/inject_time.txt","1001\n")
            z.writestr("data/torai-OB/other_loss/1/inject_time.txt","1000\n")
        with zipfile.ZipFile(buf) as z:
            p=[]
            self.assertEqual(match_case(z,{"system":"OB","scenario":"emailservice_loss","anchor":1000},p),"data/torai-OB/emailservice_loss/1")
            self.assertEqual(len(p),2)
            with self.assertRaises(ValueError):match_case(z,{"system":"OB","scenario":"emailservice_loss","anchor":1002},[])
    def test_reject_full_download(self):
        class Response:
            status=200
            headers={}
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):raise AssertionError("Must not read body")
        with patch("scripts.audits.mm_02b_official.urlopen",return_value=Response()):
            with self.assertRaises(ValueError):RangeZip().read(12)
    def test_exact_range(self):
        class Response:
            status=206
            headers={"Content-Range":"bytes 3-5/10"}
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):return b"abc"
        with patch("scripts.audits.mm_02b_official.urlopen",return_value=Response()):
            r=RangeZip(size=10);r.seek(3)
            self.assertEqual(r.read(3),b"abc");self.assertEqual(r.tell(),6)
            self.assertEqual(r.received,3)
    def test_window(self):
        d=pd.DataFrame({"time":[879,880,999,1000,1119,1120],"s_cpu":[1,2,3,4,5,6]})
        self.assertEqual(cut(d,1000).time.tolist(),[880,999,1000,1119])
    def test_dedup_failure_denominator(self):
        self.assertEqual(coarse(["frontendservice_A","frontend_cpu","carts-db_cpu","carts_cpu"],"OB"),["frontend","carts-db","carts"])
        e=summarize([{"methods":{"TORAI":{"status":"OK","root_rank":1}}},{"methods":{}}],"TORAI")
        self.assertEqual(e["ac1"],.5);self.assertEqual(e["executed"],1)
if __name__=="__main__":unittest.main()

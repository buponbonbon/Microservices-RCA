import unittest
import pandas as pd
from scripts.audits.mm_02c_matched import summaries,simple_scores,score_rank,CHANNELS
class MatchedContract(unittest.TestCase):
    def test_features_and_absence(self):
        d={"metric":pd.DataFrame({"time":[1,2,3,4],"svc_cpu":[1,1,3,4],"other_cpu":[1,1,1,1]}),"logts":pd.DataFrame({"time":[1,2,3,4],"svc_log":[0,0,1,2]}),"tracets_err":pd.DataFrame(),"tracets_lat":pd.DataFrame()}
        rows=summaries(d,"SS",3)
        self.assertEqual([r["service"] for r in rows],["other","svc"])
        self.assertFalse(rows[0]["modalities"]["logts"]["available"])
        self.assertIsNone(simple_scores(rows)["T"])
        self.assertEqual(score_rank(simple_scores(rows)["M"],1),1)
        self.assertEqual(score_rank(simple_scores(rows)["MLT_equal"],1),1)
    def test_pessimistic_tie(self):
        self.assertEqual(score_rank([.5,.5,0],0),2)
        self.assertIsNone(score_rank([0,0],1))
        self.assertIsNone(score_rank(None,0))
    def test_trace_alias(self):
        d={k:pd.DataFrame() for k in CHANNELS}
        d["metric"]=pd.DataFrame({"time":[1,2],"frontend_cpu":[1,2]})
        d["tracets_lat"]=pd.DataFrame({"time":[1,2],"frontendservice_latency":[1,2]})
        self.assertEqual(len(summaries(d,"OB",2)),1)
if __name__=="__main__":unittest.main()

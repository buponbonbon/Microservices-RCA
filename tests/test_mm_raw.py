import unittest
import pandas as pd
from scripts.audits.mm_03c_raw import spans,events

class Contract(unittest.TestCase):
    def test_sanitized(self):
        d=pd.DataFrame(dict(t=[-1,2],container_name=['a','a'],message=['ok','chaosblade injected error']))
        f,m=events(d)
        self.assertEqual((m['markers'],m['severity']),(1,0))
        self.assertEqual(f,events(d.assign(message=['service01 cpu','id 123']))[0])
    def test_edges(self):
        d=pd.DataFrame(dict(t=[-2,-1,0,1,119.9],duration=[500000]*5,statusCode=[200]*5,
                            serviceName=['a','b','a','b','c'],traceID=['x']*5,
                            spanID=['1','2','3','4','5'],parentSpanID=['','1','','3','4']))
        a,e,m=spans(d,False)
        self.assertEqual(e[0][:2],['a','b'])
        self.assertEqual((m['cross'],m['excluded']),(2,1))
        self.assertEqual(spans(pd.concat([d,d.iloc[:1]]),False)[2]['cross'],1)

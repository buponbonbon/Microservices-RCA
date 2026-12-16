import unittest
from scripts.audits.mm09r import *

class Clock(unittest.TestCase):
    def setUp(self):
        self.d=dict(fault_start=120,fault_end=300)
        self.items=[dict(folder=t+j,key=k,minute=t,path=str(t)+k,pass_clock=True,sha256=str(t)+k)
                    for t in (0,60,120,180,240) for j,k in enumerate(KEYS)]
    def test_match(self):
        self.assertEqual(choose(self.items,self.d,[])[0],[[str(t)+k for k in KEYS] for t in (60,180)])
    def test_exclusion(self):
        self.assertEqual(choose(self.items,self.d,[(59,61)])[0][0],[])
    def test_conflict(self):
        item=self.items[9]
        self.assertEqual(choose(self.items+[item],self.d,[])[0][1][0],'180'+M)
        self.assertEqual(choose(self.items+[dict(item,sha256='x')],self.d,[])[0][1][0],'120'+M)
    def test_boundary(self):
        with self.assertRaises(AssertionError):neighborhood(dict(index=61,partition='validation'))
        with self.assertRaises(ValueError):unique([('x',1),('x',2)])
    def test_graph(self):
        x=summarize([json.dumps({'x_cpu':[[i,0] for i in range(60)]}).encode(),
            b'timestamp_ms,container_name,message\n0,x,a\n',
            b'startTime,traceID,spanID,serviceName,duration,parentSpanID,statusCode,responseFlags\n0,a,1,x,23,,200,-\n2,a,2,y,4,1,503,-\n'])
        self.assertEqual(x['edges'],[['x','y',1]])
        self.assertEqual(x['t']['y']['error'][0],1)
        self.assertNotIn('y',x['l'])
        self.assertIsNone(x['t']['y']['duration'][1])

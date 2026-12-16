import unittest
from scripts.audits.mm09_model import build,rank
from scripts.audits.mm09_compare import *
from scripts.audits.mm09r import summarize

class Inputs(unittest.TestCase):
    def setUp(self):
        a=summarize([json.dumps({s+'_cpu':[[i,0] for i in range(60)] for s in 'xyz'}).encode(),
            b'timestamp_ms,container_name,message\n0,x,a\n',
            b'startTime,traceID,spanID,serviceName,duration,parentSpanID,statusCode,responseFlags\n0,a,1,x,23,,200,-\n2,a,2,y,4,1,503,-\n3,a,3,z,9,1,200,-\n'])
        b=copy.deepcopy(a)
        b['edges']=[['x','z',1]]
        del b['t']['y']
        self.pair=[a,b]
    def test_visibility(self):
        x=build(self.pair,roster(self.pair))
        self.assertGreater(x['GRAPH'][1,-2],0)
        self.assertEqual(x['GRAPH'][2,-2],0)
        self.assertEqual(x['MASK'][1].tolist(),[1,0,1,1,0,0])
        self.assertTrue(np.array_equal(x['M'][0],x['M'][1]))
    def test_rename(self):
        alt=json.loads(json.dumps(self.pair).replace('"x"','"q"'))
        for k,v in build(self.pair,list('xyz')).items():
            np.testing.assert_allclose(v,build(alt,list('qyz'))[k])
    def test_empty(self):
        p=perturb(self.pair,'log_loss')
        self.assertEqual(adapter(p)['logts'].shape,(24,1))
        self.assertEqual(rank(np.ones(3),0),3)
        for q in perturb(self.pair,'trace_half'):
            for u,v,w in q['edges']:self.assertTrue(u in q['t'] and v in q['t'])
    def test_stride(self):
        d=adapter(self.pair)
        pd.testing.assert_frame_equal(d['metric'].iloc[::15],frames(self.pair)['metric'])

import unittest
import numpy as np
import pandas as pd
from scripts.audits.mm_03c import features, transform, CHANNELS, REGIMES

class TestContract(unittest.TestCase):
    def setUp(self):
        self.d={k:pd.DataFrame(dict(time=np.arange(-120,120,15),a_x=[0]*8+[4]*8,aa_x=[1]*16)) for k in CHANNELS}
    def test_disjoint_prefix(self):
        f=features(self.d,'TT',0)
        self.assertEqual(set(f),{'a','aa'})
        self.assertEqual(f['a'][0][8:10],[1.,1.])
        self.assertEqual(f['aa'][0][2],0.)
        self.assertEqual(f['a'],features({k:v.rename(columns={'a_x':'zz_x'}) for k,v in self.d.items()},'TT',0)['zz'])
    def test_regimes(self):
        f=[features(transform(self.d,r,0),'TT',0) for r in REGIMES]
        self.assertEqual(f[0]['a'][1],f[4]['aa'][1])
        self.assertEqual(f[1]['a'][1][0],0)
        self.assertEqual(sum(v[2][0] for v in f[2].values()),1)
        self.assertEqual(f[3]['a'][1][8],.75)
        self.assertEqual(f[0],features(self.d,'TT',0))
    def test_labels_unused(self):
        f=features(self.d,'TT',0)
        self.assertEqual(f,features(dict(self.d,root='aa',case='foo',fault='loss'),'TT',0))
        self.d['metric']['a_inject']=1
        with self.assertRaises(ValueError): features(self.d,'TT',0)
    def test_future_rejected(self):
        self.d['metric'].loc[15,'time']=120
        with self.assertRaises(AssertionError):features(self.d,'TT',0)

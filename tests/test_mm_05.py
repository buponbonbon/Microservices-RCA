import unittest
import numpy as np
from scripts.audits.mm_04 import paired,stats
from scripts.audits.mm_05_score import decide, ARMS

class TestScreen(unittest.TestCase):
    def test_cluster_repeats(self):
        g=np.repeat(np.arange(6),3)
        s=np.repeat(['OB','SS','TT'],6)
        b=np.full((18,4),2)
        a=b.copy();a[0:3]=1
        p=paired(a,b,g,s)
        self.assertEqual(p['gain'],12)
        self.assertEqual(p['positive_groups'],1)
        self.assertEqual(p['leave_group_out_pp'][0],0.)
        self.assertEqual(p['interval_pp'][0],0.)
        self.assertEqual(stats([0,2,1]),[3,1,2,.5])
    def test_gate(self):
        p={m:{'stress':dict(delta_pp=5.,leave_group_out_pp=[1.,7.])} for m in ['MS_BARO','TORAI']+ARMS}
        p['TORAI']['stress']['failed_as_hits_pp']=5.
        p['TORAI']['clean']=dict(delta_pp=-2.,failed_as_hits_pp=-2.)
        self.assertTrue(all(decide(p).values()))
        p['B_ML']['stress']['leave_group_out_pp'][0]=0.
        self.assertFalse(decide(p)['stable_B_ML'])
        p['TORAI']['stress']['failed_as_hits_pp']=4.
        self.assertFalse(decide(p)['TORAI_stress'])

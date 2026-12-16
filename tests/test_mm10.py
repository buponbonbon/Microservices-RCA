import unittest
from scripts.audits.mm10_report import *
from scripts.audits.mm10_validation import plan,folders

class Confirm(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual([d['index'] for d in plan()],list(range(61,81)))
        with self.assertRaises(AssertionError):folders(dict(index=81,partition='test'))
    def test_paired(self):
        x=np.ones(20); y=np.zeros(20)
        self.assertEqual(contrast(x,y)['block'],[1.,1.])
        self.assertEqual(contrast(x,x)['p_exact_unadjusted'],1)
    def test_screen(self):
        v={(m,r):np.zeros(20) for m in METHODS for r in STRESS}
        v['2_C_FULL','clean'][:]=1
        self.assertTrue(all(decision(v,20,5)[0].values()))
        self.assertFalse(all(decision(v,15,5)[0].values()))
        v['1_C_CONCAT','clean'][:]=1
        self.assertFalse(all(decision(v,20,5)[0].values()))

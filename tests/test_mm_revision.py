import unittest
from scripts.audits.mm_03d_revision import *

class Test(unittest.TestCase):
    def test_neutral(self):
        d,l=interactions(np.zeros((4,4,15)))
        self.assertFalse(d.any() or l.any())
    def test_equivariance(self):
        v=np.random.default_rng(17).random((6,4,15))
        d,l=interactions(v)
        p=[2,4,3,5,1,0]
        a,b=interactions(v[p])
        self.assertTrue(np.allclose(d[p],a) and np.allclose(l[p],b))
        v[:,:,10:14]=v[:,:,10:14][:,:,::-1]
        a,b=interactions(v)
        self.assertTrue(np.allclose(d,a) and np.allclose(-l,b))
    def test_tie(self):
        np.testing.assert_allclose(margin(np.array([.5,.5,.2])),[0.,0.,-.3])

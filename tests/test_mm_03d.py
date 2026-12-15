import unittest
from scipy.optimize import check_grad
from scripts.audits.mm_03d import *

class Model(unittest.TestCase):
    def test_gated_gradient(self):
        rng=np.random.default_rng(17)
        v=rng.random((6,4,15))
        v[:,:,0]=1
        v[:,2:]=0
        a=design(dict(zip(range(6),v)),'LOCAL')
        data=pack([a,a])
        t=rng.normal(size=a[0][0].size+a[1][0].size)
        def fun(b):return loss(b,data,[0,4],True,.01)
        self.assertLess(check_grad(lambda b:fun(b)[0],lambda b:fun(b)[1],t),1e-5)
        y,w,_=predict(t,data,True)
        self.assertFalse(w[:,2].any())
        self.assertGreater(w[:,0].ptp() if hasattr(w[:,0],'ptp') else np.ptp(w[:,0]),0.)
    def test_graph_direction(self):
        r=dict(logs={},traces={},edges=[['a','b',1,2,3,None,None]])
        self.assertTrue(np.array_equal(*raw_delta(['a','b'],r,False)))
        self.assertFalse(np.array_equal(*raw_delta(['a','b'],r,True)))
    def test_ranks(self):
        self.assertEqual(rank(np.array([3.,3.,0]),0),2)
        self.assertIsNone(rank(np.array([-np.inf]),0))

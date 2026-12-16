"""Structural tests only. Fixtures are never included in the evidence ledger."""
from scripts.audits.mm11 import *
import unittest

class TestAttribution(unittest.TestCase):
    def setUp(self):
        names=list('abcd')
        def phase(f):
            services='abd' if f else 'abc'
            t={s:dict(count=[v+1]*12,error=[0]*12,duration=[v+1,None]*6)
               for v,s in enumerate(services)}
            return dict(m={s:{'cpu':[j+1]*12} for j,s in enumerate(names)},
                        l={s:[j]*12 for j,s in enumerate(names)},t=t,
                        edges=[['b','a',3],['b',services[2],7]])
        self.p=[phase(False),phase(True)]
        self.n=names
        self.x=build(self.p,names,False)
    def test_same_mask_permutations(self):
        groups=strata(self.x['MASK'])
        ix=donors(groups,4,np.random.default_rng(0))
        self.assertTrue((ix[:,2:]==[2,3]).all())
        self.assertTrue((ix[:,0]==1).any())
        self.assertTrue((ix[:,0]==0).any())
    def test_pre_and_active_are_paired(self):
        ix=np.asarray([[1,0,2,3]])
        ids=np.arange(4)[None,:]
        for d in [(ix,ids,ids),(ids,ix,ids),(ids,ids,ix),(ix,ix,ix)]:
            agree(assign(self.x,d),reference(self.p,self.n,[v[0] for v in d]))
    def test_bad_permutation_rejected(self):
        bad=np.asarray([[0,1,3,2]])
        with self.assertRaises(AssertionError):assign(self.x,[bad]*3)
    def test_edge_deletion_all_phases(self):
        for phases in [[True,False],[False,True],[True,True]]:
            deleted=np.zeros((1,2,4),bool)
            deleted[0,:,1]=phases
            agree(drop(self.x,adjacency(self.p,self.n),deleted),
                  reference(self.p,self.n,removed=deleted[0]))
    def test_zero_is_observed(self):
        self.assertEqual(self.x['MASK'][0,1],1)
        self.assertEqual(self.x['MASK'][2,5],0)
        self.assertEqual(self.x['MASK'][3,2],0)
    def test_exact_joint(self):
        scores=np.array([10.,1.,2.,3.])
        self.assertEqual(np.mean([rank(scores,i)==1 for i in [0,1]]),.5)
        self.assertEqual(rank(np.ones(4),0),4)

import unittest
from scripts.audits.mm_02a_baseline_smoke import normalized,rank,mean,methods,metrics
class BaselineContract(unittest.TestCase):
    def test_tie_and_missing(self):
        self.assertEqual(normalized([2,2,0,None]),[.375,.375,0,0])
        self.assertEqual(rank([.375,.375,0,0],0),2)
        self.assertIsNone(rank([0,0],0))
        self.assertIsNone(rank([1,0],1))
    def test_missing_modality(self):
        self.assertEqual(mean([[1,0],None,[0,1]]),[.5,.5])
        self.assertIsNone(mean([None,None]))
    def test_denominator(self):
        self.assertEqual(metrics([1,2,None]),{"n":3,"abstentions":1,"ac1":1/3,"ac3":2/3,"mrr":.5})
if __name__=="__main__":unittest.main()

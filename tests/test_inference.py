import unittest
import numpy as np
from inference import predict,METHODS

class FrozenInferenceTests(unittest.TestCase):
    def test_synthetic_missing_and_numeric_inputs(self):
        X=np.vstack([np.zeros(79),np.full(79,np.nan),np.ones(79)])
        for year in (2023,2024,2025):
            for method in METHODS:
                P=predict(X,year,method,[0,15.5,30,180,365,540,731,2700])
                self.assertEqual(P.shape,(3,8,3))
                np.testing.assert_allclose(P[:,0],[ [1,0,0] ]*3,atol=1e-14)
                np.testing.assert_allclose(P.sum(-1),1,atol=1e-12)
                self.assertGreaterEqual(P.min(),-1e-12)
                self.assertGreaterEqual(np.diff(P[:,:,1:],axis=1).min(),-1e-12)
    def test_reject_wrong_feature_matrix(self):
        with self.assertRaises(ValueError):predict(np.zeros((1,78)))
        with self.assertRaises(ValueError):predict(np.full((1,79),np.inf))

if __name__=='__main__':unittest.main()

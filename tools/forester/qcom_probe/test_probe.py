import unittest
import numpy as np
from qcom_numerical_probe import cases, metrics
class ProbeTests(unittest.TestCase):
    def test_cases(self):
        rows = list(cases(np))
        self.assertEqual(len(rows), 4)
        for _, img, calib in rows:
            self.assertEqual(img.shape, (1, 1382400))
            self.assertEqual(calib.shape, (1, 3))
    def test_exact(self):
        a = np.zeros((1,596), dtype=np.float32)
        self.assertEqual(metrics(np,a,a)["mismatches"],0)
    def test_mismatch(self):
        a = np.zeros((1,596), dtype=np.float32)
        b = a.copy()
        b[0,10] = .03
        self.assertEqual(metrics(np,a,b)["mismatches"],1)
    def test_invalid(self):
        a = np.zeros((1,596), dtype=np.float32)
        b = a.copy()
        b[0,0] = np.nan
        with self.assertRaises(ValueError):
            metrics(np,a,b)
        with self.assertRaises(ValueError):
            metrics(np,a,b[:,:1])

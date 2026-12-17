import unittest
import numpy as np
import pandas as pd

from analysis.retention.analyze_results import choose, interval, indices, family_means
from analysis.retention.common import PLAN


class StatsTests(unittest.TestCase):
    def test_one_vote_per_family(self):
        data = pd.DataFrame({"family":["a","b","b","b"],"x":[1,0,0,0]})
        self.assertEqual(family_means(data,["x"]).x.mean(),.5)

    def test_paired_vectors(self):
        x = np.column_stack([np.arange(40), np.arange(40)+10])
        take = indices(len(x))
        self.assertEqual(take.shape,(PLAN["draws"],40))
        a = x[take]
        self.assertTrue((a[:,:,1] - a[:,:,0] == 10).all())
        self.assertTrue(np.array_equal(take,indices(len(x))))
        self.assertTrue(np.allclose(interval(x[:,0]),np.percentile(a[:,:,0].mean(1),[2.5,97.5])))
        self.assertTrue(np.isnan(interval([1.,np.nan])).all())

    def test_constraint(self):
        df = pd.DataFrame(dict(strength=[0,.1,.2,.3],exposure=[.7,.6,.6,.2],
                               rer=[.95,.90,.9,.7],warning=[.1,.2,np.nan,.3]))
        self.assertEqual(choose(df,"rer",.9),.1)
        self.assertIsNone(choose(df,"warning",.8))

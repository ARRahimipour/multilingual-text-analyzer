"""Run these against the actual patched v5 checkout."""
import contextlib
import io
import json
import unittest
import numpy as np
from nlp_analyzer.lab import OPERATIONS, run_lab
from nlp_analyzer.cli import main
from nlp_analyzer.course_extensions import vectorize


class HotfixIntegrationTests(unittest.TestCase):
    def test_existing_l1_and_l2_paths(self):
        corpus=['a a b','a c c']
        for norm in ('l1','l2','none'):
            _,_,x,_,_,transform=vectorize(corpus,language='en',norm=norm)
            if norm=='l1': np.testing.assert_allclose(np.asarray(abs(x).sum(axis=1)).ravel(),1)
            elif norm=='l2': np.testing.assert_allclose(np.sqrt(np.asarray(x.multiply(x).sum(axis=1)).ravel()),1)
            self.assertEqual(transform(x).shape,x.shape)
    def test_lab_registry(self):
        self.assertIn('six_stages',OPERATIONS)
        self.assertIn('embeddings',OPERATIONS)
        self.assertIn('sequence_compare',OPERATIONS)
        self.assertEqual(run_lab('cooccurrence','',['one two three'],language='en')['shape'],[3,3])
    def test_cli_dispatch(self):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(main(['--lab','recurrent_dynamics','--text','demo']),0)
        self.assertIn('states',json.loads(buf.getvalue()))

if __name__=='__main__': unittest.main()

"""Session 5–6 regression tests; run with unittest or pytest."""
import json
from pathlib import Path
import unittest
import importlib.util
import math
from nlp_analyzer.advanced_lab import (tokens,sentences,cooccurrence,embeddings,embedding_compare,sequence_compare,recurrent_dynamics,split_records,run_advanced)

EXAMPLES=Path(__file__).resolve().parents[1]/'examples'

def records(name):
    return [json.loads(line) for line in (EXAMPLES/name).read_text(encoding='utf-8').splitlines()]

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        self.train=records('advanced_train_fa.jsonl'); self.test=records('advanced_holdout_fa.jsonl')
    def test_persian_zwnj(self):
        self.assertEqual(tokens('كتاب‌ها را نمی‌خوانم'),['کتاب‌ها','را','نمی‌خوانم'])
    def test_sentence_boundary(self):
        self.assertEqual(sentences(['a b. c d!'],'en'),[['a','b'],['c','d']])
    def test_sparse_counts(self):
        r=cooccurrence(['a b. c d'],'en',window=1,dimensions=2)
        self.assertEqual(r['nnz'],4); self.assertEqual(r['cooccurrence_preview'][0][2],0)
        self.assertEqual(r['dimensions'],2)
    def test_invalid_window(self):
        with self.assertRaises(ValueError): cooccurrence(['a b'],'en',window=0)
    def test_order(self):
        r=recurrent_dynamics(); self.assertNotEqual(r['states']['not good'][-1],r['states']['good not'][-1])
    def test_leakage(self):
        with self.assertRaisesRegex(ValueError,'overlap'): split_records(self.train,self.train,'fa',42)
    def test_adapter(self):
        r=run_advanced('cooccurrence','',['a b c'],language='en',advanced={'dimensions':2}); self.assertEqual(r['dimensions'],2)
    def test_unknown_option(self):
        with self.assertRaises(ValueError): run_advanced('cooccurrence','',['a b'],advanced={'unknown':1})
    @unittest.skipUnless(importlib.util.find_spec('gensim'),'Gensim optional')
    def test_embeddings(self):
        corpus=['cat dog pet','dog cat animal','pet animal dog']*3
        for arch in ['cbow','skipgram','fasttext']:
            r=embeddings(corpus,'cat cats',language='en',architecture=arch,dimensions=8,epochs=2)
            self.assertEqual(len(r['query_vector']),8); self.assertEqual(r['neighbors'][1]['in_training_vocabulary'],False)
            self.assertEqual(r['neighbors'][1]['vector_available'],arch=='fasttext')
    @unittest.skipUnless(importlib.util.find_spec('gensim'),'Gensim optional')
    def test_local_glove_loader(self):
        import tempfile
        import importlib.util as loader
        spec=loader.spec_from_file_location('inspect_glove',EXAMPLES.parent/'scripts'/'inspect_glove.py')
        module=loader.module_from_spec(spec); spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'glove.txt'; path.write_text('cat 1 0\ndog 0.9 0.1\ncar 0 1\n',encoding='utf-8')
            result=module.inspect_glove(path,['cat','missing'],limit=3,top_k=1)
            self.assertEqual(result['neighbors'][0]['nearest'][0]['word'],'dog')
            self.assertFalse(result['neighbors'][1]['in_loaded_vocabulary'])
    @unittest.skipUnless(importlib.util.find_spec('gensim'),'Gensim optional')
    def test_repeated_seed(self):
        r=embedding_compare(self.train,self.test,seeds=[42,43],dimensions=8,epochs=2)
        self.assertEqual(len(r['rows']),10); self.assertTrue(all(x['test_size']==8 for x in r['rows']))
        self.assertTrue(all(0<=x['accuracy']<=1 for x in r['rows']))
    @unittest.skipUnless(importlib.util.find_spec('torch') and importlib.util.find_spec('gensim'),'Torch and Gensim optional')
    def test_sequences(self):
        r=sequence_compare(self.train,self.test,epochs=2,dimensions=8,hidden=8,batch_size=4)
        self.assertEqual(len(r['rows']),6); self.assertEqual(r['test_size'],8)
        self.assertEqual(r['train_size']+r['validation_size'],24)
        self.assertTrue(all(math.isfinite(x['history'][0]['train_loss']) for x in r['rows'] if 'history' in x))

if __name__=='__main__': unittest.main()

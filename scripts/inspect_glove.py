"""Inspect an explicitly supplied local GloVe text file (no automatic downloads)."""
import argparse
import json
from pathlib import Path


def inspect_glove(path, words, limit=50000, top_k=5):
    from gensim.models import KeyedVectors
    if not 1<=limit<=200000 or not 1<=top_k<=50:
        raise ValueError('limit must be 1–200000, top_k 1–50.')
    import numpy as np
    from itertools import islice
    vocab=[]; vectors=[]; dimension=None; seen=set()
    with Path(path).open(encoding='utf-8-sig') as source:
        for number,line in enumerate(islice(source,limit),1):
            parts=line.split()
            if len(parts)<3: raise ValueError(f'Invalid GloVe row {number}.')
            word=parts[0]; vector=np.asarray(parts[1:],dtype=np.float32)
            if dimension is None:
                dimension=len(vector)
                if dimension>2048 or dimension*limit>100_000_000: raise ValueError('Requested vector subset is too large; lower --limit.')
            if len(vector)!=dimension or not np.isfinite(vector).all() or word in seen:
                raise ValueError(f'Invalid or duplicate vector at row {number}.')
            seen.add(word); vocab.append(word); vectors.append(vector)
    if not vocab: raise ValueError('No vectors found.')
    model=KeyedVectors(vector_size=dimension); model.add_vectors(vocab,np.stack(vectors))
    return {'source':str(path),'loaded_vocabulary':len(model),'dimensions':model.vector_size,
            'neighbors':[{'word':w,'in_loaded_vocabulary':w in model,'nearest':[{'word':v,'cosine':float(s)} for v,s in model.most_similar(w,topn=top_k)] if w in model else []} for w in words],
            'note':'Local pretrained GloVe subset; not trained by this project. Missing words may be outside the loaded limit.'}


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('glove',type=Path); p.add_argument('words',nargs='+'); p.add_argument('--limit',type=int,default=50000); p.add_argument('--top-k',type=int,default=5); p.add_argument('--output',type=Path); a=p.parse_args()
    if a.output and a.output.resolve()==a.glove.resolve(): p.error('Output must differ from vector file.')
    try:
        report=json.dumps(inspect_glove(a.glove,a.words,a.limit,a.top_k),ensure_ascii=False,indent=2,allow_nan=False)
        if a.output: a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(report,encoding='utf-8')
        else: print(report)
    except (OSError,ValueError,ImportError) as exc: p.error(str(exc))

if __name__=='__main__': main()

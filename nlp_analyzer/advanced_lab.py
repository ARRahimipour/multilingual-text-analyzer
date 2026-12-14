"""Sessions 5–6: local, reproducible embedding and sequence experiments."""
from collections import Counter
import math
import re
import time
import unicodedata

OPERATIONS = ('cooccurrence', 'embeddings', 'embedding_compare', 'sequence_compare', 'recurrent_dynamics')


def tokens(text, language='fa'):
    if language not in ('fa', 'en'):
        raise ValueError('Language must be fa or en.')
    if not isinstance(text, str):
        raise ValueError('Documents must be strings.')
    text = unicodedata.normalize('NFKC', text).casefold()
    if language == 'fa':
        text = text.translate(str.maketrans('يك', 'یک'))
    # Keep ZWNJ inside words; never discard negation or perform stemming.
    return re.findall(r'[^\W_]+(?:\u200c[^\W_]+)*', text, flags=re.UNICODE)


def sentences(corpus, language):
    if not corpus or isinstance(corpus, str):
        raise ValueError('Provide a nonempty corpus, one document per line.')
    result = [tokens(s, language) for doc in corpus for s in re.split(r'[.!?؟\n]+', doc)]
    result = [s for s in result if s]
    if not result:
        raise ValueError('Corpus has no tokens.')
    return result


def bounded(value, lo, hi, name):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f'{name} must be an integer in [{lo}, {hi}].')
    return value


def cooccurrence(corpus, language='fa', window=2, min_count=1, max_vocab=5000, dimensions=32, random_state=42):
    import numpy as np
    from scipy.sparse import coo_matrix
    from sklearn.decomposition import TruncatedSVD
    bounded(window, 1, 20, 'window'); bounded(min_count, 1, 100000, 'min_count')
    bounded(max_vocab, 2, 20000, 'max_vocab'); bounded(dimensions, 1, 512, 'dimensions')
    docs = sentences(corpus, language); freq = Counter(w for d in docs for w in d)
    vocab = [w for w, c in sorted(freq.items(), key=lambda p: (-p[1], p[0])) if c >= min_count][:max_vocab]
    index = {w: i for i, w in enumerate(vocab)}; pairs = Counter()
    for doc in docs:
        for i, word in enumerate(doc):
            if word not in index: continue
            for j in range(max(0, i-window), min(len(doc), i+window+1)):
                if j != i and doc[j] in index:
                    pairs[index[word], index[doc[j]]] += 1
    if len(vocab) < 2 or not pairs:
        raise ValueError('Need at least two retained words and one context pair.')
    entries = list(pairs.items()); rr, cc = zip(*(ij for ij, _ in entries))
    mat = coo_matrix(([v for _, v in entries], (rr, cc)), shape=(len(vocab),)*2, dtype=float).tocsr()
    coo = mat.tocoo(); row = np.asarray(mat.sum(axis=1)).ravel(); col = np.asarray(mat.sum(axis=0)).ravel()
    val = np.maximum(0, np.log(coo.data * mat.sum() / (row[coo.row] * col[coo.col])))
    ppmi = coo_matrix((val, (coo.row, coo.col)), shape=mat.shape).tocsr(); ppmi.eliminate_zeros()
    k = min(dimensions, len(vocab)-1)
    reduced = TruncatedSVD(n_components=k, random_state=random_state).fit_transform(ppmi) if ppmi.nnz else np.zeros((len(vocab), k))
    return {'operation':'cooccurrence', 'vocabulary':vocab, 'shape':list(mat.shape), 'nnz':int(mat.nnz),
            'density':float(mat.nnz / (len(vocab)**2)), 'csr_bytes':int(mat.data.nbytes+mat.indices.nbytes+mat.indptr.nbytes),
            'dense_bytes':int(len(vocab)**2*8), 'ppmi_nnz':int(ppmi.nnz), 'dimensions':k,
            'cooccurrence_preview':mat[:20,:20].toarray().tolist(), 'ppmi_preview':ppmi[:20,:20].toarray().tolist(),
            'embedding_preview':reduced[:20].tolist(), 'random_state':random_state,
            'note':'Window counts stay sparse. PPMI + truncated SVD is a lossy dense representation, not a deletion of zeros. Previews show at most 20 words.'}


def train_embedding(docs, architecture='skipgram', dimensions=50, window=3, min_count=1, epochs=20, random_state=42):
    from gensim.models import Word2Vec, FastText
    bounded(dimensions, 2, 300, 'dimensions'); bounded(window, 1, 20, 'window')
    bounded(epochs, 1, 200, 'epochs'); bounded(min_count, 1, 100000, 'min_count')
    bounded(random_state, 0, 2**32-1, 'random_state')
    if architecture not in ('cbow','skipgram','fasttext'):
        raise ValueError('Choose cbow, skipgram or fasttext.')
    kwargs = dict(sentences=docs, vector_size=dimensions, window=window, min_count=min_count,
                  sg=int(architecture != 'cbow'), negative=5, hs=0, epochs=epochs, workers=1, seed=random_state, sample=0)
    if architecture == 'fasttext':
        return FastText(**kwargs, min_n=3, max_n=6, bucket=20000)
    return Word2Vec(**kwargs)


def document_vector(wv, doc):
    import numpy as np
    found = [wv[w] for w in doc if w in wv]
    return np.mean(found, axis=0) if found else np.zeros(wv.vector_size, dtype=np.float32)


def embeddings(corpus, query='', language='fa', architecture='skipgram', dimensions=50, window=3,
               min_count=1, epochs=20, random_state=42, top_k=5, analogy=None, similarity_pairs=None):
    import numpy as np
    from sklearn.decomposition import PCA
    bounded(top_k, 1, 30, 'top_k')
    docs = sentences(corpus, language); start = time.perf_counter()
    model = train_embedding(docs, architecture, dimensions, window, min_count, epochs, random_state)
    elapsed = time.perf_counter()-start; wv = model.wv
    query_tokens = tokens(query, language); neighbors = []
    for w in dict.fromkeys(query_tokens):
        known = w in wv.key_to_index
        usable = w in wv
        neighbors.append({'word':w, 'in_training_vocabulary':known, 'vector_available':usable,
                          'nearest': [{'word':n, 'cosine':float(s)} for n,s in wv.most_similar(w, topn=top_k)] if usable else []})
    vocab = list(wv.index_to_key[:100]); vectors = np.array([wv[w] for w in vocab]); coords = []
    if len(vocab) >= 2:
        projected = PCA(n_components=2).fit_transform(vectors)
        coords = [{'word':w,'x':float(x),'y':float(y)} for w,(x,y) in zip(vocab,projected)]
    result = {'operation':'embeddings','architecture':architecture,'vocabulary_size':len(wv), 'dimensions':dimensions,
              'random_state':random_state,'workers':1,'training_seconds':elapsed,'neighbors':neighbors,
              'query_vector':document_vector(wv,query_tokens).tolist(),'pca_coordinates':coords,
              'note':'Small local corpus; neighbors/PCA are descriptive, not proof of semantic accuracy. FastText may infer vectors for unseen words.'}
    if analogy is not None:
        if not isinstance(analogy,list) or len(analogy)!=3 or not all(isinstance(w,str) for w in analogy):
            raise ValueError('analogy must be [a,b,c] for b-a+c.')
        a,b,c = analogy
        result['analogy'] = {'input':analogy,'matches':[{'word':n,'cosine':float(s)} for n,s in wv.most_similar(positive=[b,c],negative=[a],topn=top_k)] if all(w in wv for w in analogy) else []}
    if similarity_pairs is not None:
        from scipy.stats import spearmanr
        if not isinstance(similarity_pairs, list): raise ValueError('similarity_pairs must be a list of [word1, word2, human_score].')
        scored=[]
        for pair in similarity_pairs:
            if not isinstance(pair, list) or len(pair)!=3 or not all(isinstance(w,str) for w in pair[:2]) or not isinstance(pair[2],(int,float)) or not math.isfinite(pair[2]):
                raise ValueError('Each similarity pair must be [word1, word2, finite human_score].')
            a,b,h=pair
            if a in wv and b in wv: scored.append({'word1':a,'word2':b,'human_score':h,'cosine':float(wv.similarity(a,b))})
        rho=None
        if len(scored)>=3 and len(set(x['human_score'] for x in scored))>1 and len(set(x['cosine'] for x in scored))>1:
            value=float(spearmanr([x['human_score'] for x in scored],[x['cosine'] for x in scored]).statistic)
            if math.isfinite(value): rho=value
        result['intrinsic_evaluation']={'pairs':scored,'provided_pairs':len(similarity_pairs),'spearman_rho':rho,'note':'Only pairs with available vectors are scored. Provide independently annotated word similarities.'}
    return result


def split_records(records, holdout, language, seed, test_size=.25):
    from sklearn.model_selection import train_test_split
    def checked(data):
        if not isinstance(data,list) or not data: raise ValueError('Supply labeled JSONL records.')
        keys=[]
        for r in data:
            if not isinstance(r,dict) or not isinstance(r.get('text'),str) or not isinstance(r.get('label'),str) or not r['label']:
                raise ValueError('Each record needs text and a nonempty string label.')
            key=tuple(tokens(r['text'],language))
            if not key: raise ValueError('Empty token sequence.')
            keys.append(key)
        if len(set(keys))!=len(keys): raise ValueError('Duplicate normalized documents.')
        return set(keys)
    a=checked(records)
    if len({r['label'] for r in records})<2: raise ValueError('At least two labels required.')
    if holdout is not None:
        b=checked(holdout)
        if a & b: raise ValueError('Normalized train/test overlap.')
        train,test=records,holdout
    else:
        train,test=train_test_split(records,test_size=test_size,random_state=seed,stratify=[r['label'] for r in records])
    if {r['label'] for r in train}!={r['label'] for r in test}:
        raise ValueError('Every class must occur in both train and test.')
    return train,test


def metrics(actual,predicted,labels):
    from sklearn.metrics import accuracy_score, f1_score, confusion_matrix, precision_score, recall_score
    return {'accuracy':float(accuracy_score(actual,predicted)), 'f1_macro':float(f1_score(actual,predicted,labels=labels,average='macro',zero_division=0)),
            'precision_macro':float(precision_score(actual,predicted,labels=labels,average='macro',zero_division=0)),
            'recall_macro':float(recall_score(actual,predicted,labels=labels,average='macro',zero_division=0)),
            'confusion_matrix':confusion_matrix(actual,predicted,labels=labels).tolist()}


def tfidf_baseline(train,test,language,seed,ngram_max=2,norm='l2'):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    bounded(ngram_max,1,5,'ngram_max')
    if norm not in ('l1','l2',None): raise ValueError('norm must be l1, l2 or null.')
    vec=TfidfVectorizer(tokenizer=lambda t:tokens(t,language),token_pattern=None,lowercase=False,ngram_range=(1,ngram_max),norm=norm)
    x=vec.fit_transform([r['text'] for r in train]); z=vec.transform([r['text'] for r in test]); model=LogisticRegression(max_iter=1000,random_state=seed)
    model.fit(x,[r['label'] for r in train]); return model.predict(z).tolist()


def embedding_compare(training_records,evaluation_records=None,language='fa',seeds=(42,43,44),dimensions=50,window=3,epochs=20,min_count=1,test_size=.25):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    if not isinstance(seeds,(list,tuple)) or not 1<=len(seeds)<=10 or len(set(seeds))!=len(seeds): raise ValueError('Provide 1–10 distinct seeds.')
    rows=[]
    for seed in seeds:
        bounded(seed,0,2**32-1,'seed'); train,test=split_records(training_records,evaluation_records,language,seed,test_size)
        docs=[tokens(r['text'],language) for r in train]; target=[r['label'] for r in train]; actual=[r['label'] for r in test]; labels=sorted(set(target))
        for name in ('tfidf_l1','tfidf_l2','cbow','skipgram','fasttext'):
            start=time.perf_counter(); coverage=None
            if name.startswith('tfidf'):
                pred=tfidf_baseline(train,test,language,seed,norm=name[-2:])
            else:
                model=train_embedding(sentences([r['text'] for r in train],language),name,dimensions,window,min_count,epochs,seed); wv=model.wv
                clf=LogisticRegression(max_iter=1000,random_state=seed)
                clf.fit(np.stack([document_vector(wv,d) for d in docs]),target)
                td=[tokens(r['text'],language) for r in test]; pred=clf.predict(np.stack([document_vector(wv,d) for d in td])).tolist()
                coverage=sum(w in wv.key_to_index for d in td for w in d)/sum(map(len,td))
            rows.append(dict(model=name,seed=seed,train_size=len(train),test_size=len(test),training_vocab_coverage=coverage,seconds=time.perf_counter()-start,**metrics(actual,pred,labels)))
    summary=[]
    for name in dict.fromkeys(r['model'] for r in rows):
        group=[r for r in rows if r['model']==name]
        summary.append({'model':name, 'accuracy_mean':float(np.mean([r['accuracy'] for r in group])), 'accuracy_std':float(np.std([r['accuracy'] for r in group],ddof=1)) if len(group)>1 else None,'macro_f1_mean':float(np.mean([r['f1_macro'] for r in group])), 'macro_f1_std':float(np.std([r['f1_macro'] for r in group],ddof=1)) if len(group)>1 else None})
    return {'operation':'embedding_compare','rows':rows,'summary':summary,'class_order':labels,'seeds':list(seeds),'note':'Train-only embedding/vocabulary and matched splits. No model is assumed superior. Seeds are repeated runs, not independent datasets; no significance claim.'}


def recurrent_dynamics():
    import numpy as np
    wx=np.array([[.5,-.4],[.2,.7]]); wh=np.array([[.6,.1],[-.2,.5]])
    vectors={'not':np.array([1.,0.]),'good':np.array([0.,1.])}
    traces={}
    for seq in [('not','good'),('good','not')]:
        h=np.zeros(2); states=[]
        for word in seq:
            h=np.tanh(wx@vectors[word]+wh@h); states.append(h.tolist())
        traces[' '.join(seq)]=states
    return {'operation':'recurrent_dynamics','states':traces,'gradient_factors':[{'factor':f,'steps':t,'power':f**t} for f in (.9,.99,1.,1.1) for t in (10,50,100)],
            'note':'Illustrative fixed weights and scalar products, not a measured neural gradient. LSTM additive memory path can mitigate but not eliminate vanishing gradients.'}


def sequence_compare(training_records,evaluation_records=None,language='fa',random_state=42,
                     test_size=.25,validation_size=.25,epochs=12,batch_size=8,dimensions=32,hidden=32,
                     max_length=128,patience=4,learning_rate=.003,pretrained_init=False):
    import numpy as np
    import torch
    from torch import nn
    from torch.nn.utils.rnn import pad_sequence, pack_padded_sequence
    from sklearn.model_selection import train_test_split
    bounded(random_state,0,2**32-1,'random_state'); bounded(epochs,1,100,'epochs')
    bounded(batch_size,1,256,'batch_size'); bounded(dimensions,2,256,'dimensions'); bounded(hidden,2,256,'hidden')
    bounded(max_length,1,2048,'max_length'); bounded(patience,1,100,'patience')
    if not math.isfinite(learning_rate) or not 0 < learning_rate <= .1: raise ValueError('Invalid learning rate.')
    train,test=split_records(training_records,evaluation_records,language,random_state,test_size)
    fit,val=train_test_split(train,test_size=validation_size,random_state=random_state,stratify=[r['label'] for r in train])
    labels=sorted({r['label'] for r in fit}); label_ids={v:i for i,v in enumerate(labels)}
    if set(labels)!={r['label'] for r in train} or set(labels)!={r['label'] for r in val}:
        raise ValueError('Provide sufficient training records for stratified validation.')
    if not isinstance(pretrained_init,bool): raise ValueError('pretrained_init must be boolean.')
    counts=Counter(w for r in fit for w in tokens(r['text'],language))
    vocab={w:i+2 for i,(w,_) in enumerate(sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:30000])}
    def encoded(records):
        return [(torch.tensor([vocab.get(w,1) for w in tokens(r['text'],language)[:max_length]],dtype=torch.long),label_ids[r['label']]) for r in records]
    def collate(batch):
        seq,y=zip(*batch); lengths=torch.tensor([len(s) for s in seq]); return pad_sequence(seq,batch_first=True,padding_value=0),lengths,torch.tensor(y)
    class Classifier(nn.Module):
        def __init__(self,kind):
            super().__init__(); self.emb=nn.Embedding(len(vocab)+2,dimensions,padding_idx=0); self.kind=kind
            cls={'rnn':nn.RNN,'lstm':nn.LSTM,'gru':nn.GRU,'bilstm':nn.LSTM}[kind]
            self.bidirectional=kind=='bilstm'; self.rnn=cls(dimensions,hidden,batch_first=True,bidirectional=self.bidirectional)
            self.dropout=nn.Dropout(.2); self.head=nn.Linear(hidden*(2 if self.bidirectional else 1),len(labels))
        def forward(self,x,lengths):
            packed=pack_padded_sequence(self.emb(x),lengths.cpu(),batch_first=True,enforce_sorted=False)
            _,state=self.rnn(packed); h=state[0] if self.kind in ('lstm','bilstm') else state
            final=torch.cat((h[-2],h[-1]),dim=1) if self.bidirectional else h[-1]
            return self.head(self.dropout(final))
    def evaluate(model,loader):
        model.eval(); total=0.; predictions=[]
        with torch.no_grad():
            for x,lengths,y in loader:
                logits=model(x,lengths); total+=float(nn.functional.cross_entropy(logits,y,reduction='sum'))
                predictions.extend(logits.argmax(dim=1).tolist())
        return total/len(loader.dataset),[labels[i] for i in predictions]
    actual=[r['label'] for r in test]; rows=[]; start=time.perf_counter()
    pred=tfidf_baseline(fit,test,language,random_state)
    rows.append(dict(model='tfidf_l2',seconds=time.perf_counter()-start,**metrics(actual,pred,labels)))
    start=time.perf_counter()
    from sklearn.linear_model import LogisticRegression
    # Mean of static Word2Vec vectors: train on exactly the same fit subset.
    em=train_embedding(sentences([r['text'] for r in fit],language),dimensions=dimensions,epochs=20,random_state=random_state).wv
    clf=LogisticRegression(max_iter=1000,random_state=random_state)
    clf.fit(np.stack([document_vector(em,tokens(r['text'],language)) for r in fit]),[r['label'] for r in fit])
    pred=clf.predict(np.stack([document_vector(em,tokens(r['text'],language)) for r in test])).tolist()
    rows.append(dict(model='mean_skipgram',seconds=time.perf_counter()-start,**metrics(actual,pred,labels)))
    previous_threads=torch.get_num_threads(); previous_rng=torch.random.get_rng_state()
    try:
        torch.set_num_threads(1)
        for kind in ('rnn','lstm','gru','bilstm'):
            torch.manual_seed(random_state); generator=torch.Generator().manual_seed(random_state)
            loaders=[torch.utils.data.DataLoader(encoded(data),batch_size=batch_size,shuffle=(i==0),generator=generator if i==0 else None,collate_fn=collate) for i,data in enumerate((fit,val,test))]
            model=Classifier(kind)
            if pretrained_init:
                with torch.no_grad():
                    for word, idx in vocab.items():
                        if word in em.key_to_index: model.emb.weight[idx].copy_(torch.tensor(em[word]))
            optimizer=torch.optim.Adam(model.parameters(),lr=learning_rate)
            best=math.inf; best_state=None; stale=0; history=[]; start=time.perf_counter()
            for epoch in range(1,epochs+1):
                model.train(); running=0.; max_grad=0.
                for x,lengths,y in loaders[0]:
                    optimizer.zero_grad(); loss=nn.functional.cross_entropy(model(x,lengths),y); loss.backward()
                    grad=float(nn.utils.clip_grad_norm_(model.parameters(),1.0)); max_grad=max(max_grad,grad)
                    optimizer.step(); running+=float(loss.detach())*len(y)
                vl,vp=evaluate(model,loaders[1]); vf=metrics([r['label'] for r in val],vp,labels)['f1_macro']
                if not math.isfinite(vl): raise ValueError('Non-finite training loss; adjust learning rate.')
                history.append({'epoch':epoch,'train_loss':running/len(fit),'validation_loss':vl,'validation_macro_f1':vf,'max_preclip_gradient_norm':max_grad})
                if vl < best-1e-6:
                    best=vl; best_epoch=epoch; best_state={k:v.detach().clone() for k,v in model.state_dict().items()}; stale=0
                else:
                    stale+=1
                    if stale>=patience: break
            model.load_state_dict(best_state); _,pred=evaluate(model,loaders[2]); rows.append(dict(model=kind,parameters=sum(p.numel() for p in model.parameters()),best_epoch=best_epoch,history=history,seconds=time.perf_counter()-start,**metrics(actual,pred,labels)))
    finally:
        torch.set_num_threads(previous_threads); torch.random.set_rng_state(previous_rng)
    return {'operation':'sequence_compare','rows':rows,'class_order':labels,'random_state':random_state,'train_size':len(fit),'validation_size':len(val),'test_size':len(test),'vocabulary_size':len(vocab),'batch_size':batch_size,'max_length':max_length,'pad_id':0,'unk_id':1,'device':'cpu','pretrained_init':pretrained_init,'note':'Shared fit/validation/test data. Packed sequences ignore padding. Early stopping uses validation loss only; test is evaluated after selecting the checkpoint. Embeddings are trainable; optional initialization uses fit-only Skip-gram vectors. Results are sample-specific.'}


def run_advanced(operation,text,corpus,**settings):
    """Adapter for the existing CLI and Course Lab JSON settings."""
    from inspect import signature
    mapping={'cooccurrence':cooccurrence,'embeddings':embeddings,'embedding_compare':embedding_compare,'sequence_compare':sequence_compare,'recurrent_dynamics':recurrent_dynamics}
    fn=mapping[operation]; accepted=signature(fn).parameters
    extra=settings.get('advanced',{})
    if not isinstance(extra,dict): raise ValueError('advanced must be a JSON object.')
    unknown=set(extra)-set(accepted)
    if unknown: raise ValueError('Unknown advanced options: '+', '.join(sorted(unknown)))
    kwargs={k:v for k,v in settings.items() if k in accepted}
    kwargs.update(extra)
    if 'corpus' in accepted: kwargs['corpus']=corpus
    if 'query' in accepted: kwargs['query']=text
    if 'training_records' in accepted and not kwargs.get('training_records'):
        raise ValueError('Load a labeled JSONL training corpus.')
    return fn(**kwargs)

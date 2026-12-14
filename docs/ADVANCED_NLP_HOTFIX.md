# Sessions 5–6 | Advanced NLP Hotfix

Additive update for the v5 responsive research workbench. Author: Alireza Rahimipour Anaraki — Ph.D. Candidate in Computer Engineering – Artificial Intelligence, Department of Computer Engineering, NT.B, Islamic Azad University, Tehran, Iran.

## Handout coverage

| Binder1.pdf pages | Existing / new activity |
|---|---|
| 27–99 | Existing six-stage preprocessing; unchanged |
| 58–64 | Existing tokenization, subword, batch, chunk and OOV activities; unchanged |
| 103–118 | Existing BoW, n-grams, sparse CSR, TF-IDF, cosine, retrieval and classifier experiments; add L1 normalization |
| 119–124 | `cooccurrence`: symmetric within-sentence window counts, PPMI, truncated SVD; bounded matrix previews and memory statistics |
| 125–132 | `embeddings`: Gensim CBOW, Skip-gram and FastText (negative sampling, configurable window, seed, dimensions and epochs) |
| 129–138 | Neighbors, analogy, optional human-pair Spearman correlation, PCA coordinates and mean document vectors; `embedding_compare` for matched downstream tests |
| 139–154 | `recurrent_dynamics`: numerical RNN state trace and scalar gradient-factor illustration |
| 155–159 | `sequence_compare`: TF-IDF, mean Skip-gram, RNN, LSTM, GRU, BiLSTM; padding, packed sequences, batch size, clipping, validation and early stopping |

Static embedding models do not distinguish different contextual meanings of the same word. GloVe pretrained text vectors can be inspected with the standalone local loader below; GloVe training and full contextual Transformer training are not implemented. Gensim training uses local corpora, never downloads models. No claim is made that Skip-gram is always more accurate than CBOW. The example corpus is tiny, synthetic and educational, and scores are not publishable evidence.

## Installation (existing repo)

Activate your existing `.venv` and run:

```powershell
python -m pip install -r requirements-advanced.txt
python -m unittest discover -s tests -p test_advanced_lab.py -v
python -m unittest discover -s tests -p test_advanced_integration.py -v
python run_gui.py
```

If you prefer CPU-only PyTorch, install an appropriate official CPU wheel before installing the advanced requirements. Existing dependencies are not overwritten. Use a Python version supported by your installed packages. The optional module imports heavy dependencies only when requested.

## Desktop app

Open **Course Lab** and choose one of the five new operations. **Load sample** selects the new Persian corpus and, for comparison activities, the labeled holdout and settings. **Run activity** uses the existing background worker. See Details, Matrices, Full JSON and Export JSON. For custom experiments, paste one sentence/document per line (or JSONL with `text` and `label` for comparison), choose `fa` or `en`, load a distinct holdout, and edit Advanced options. Reset Advanced options to `{}` when switching activities; unknown nested options are rejected. The existing model buttons manage tokenizers, not Word2Vec or recurrent checkpoints.

## CLI (PowerShell or CMD)

```text
python -m nlp_analyzer --lab cooccurrence --text "" --training-corpus examples/advanced_embedding_corpus_fa.txt --output results/cooccurrence.json
python -m nlp_analyzer --lab embeddings --text "پزشک" --training-corpus examples/advanced_embedding_corpus_fa.txt --lab-config examples/advanced_embedding_config.json --output results/embedding.json
python -m nlp_analyzer --lab embedding_compare --text "" --training-corpus examples/advanced_train_fa.jsonl --evaluation examples/advanced_holdout_fa.jsonl --lab-config examples/advanced_compare_config.json --output results/embedding_compare.json
python -m nlp_analyzer --lab sequence_compare --text "" --training-corpus examples/advanced_train_fa.jsonl --evaluation examples/advanced_holdout_fa.jsonl --lab-config examples/advanced_sequence_config.json --output results/sequence_compare.json
python -m nlp_analyzer --lab recurrent_dynamics --text "" --output results/recurrent_dynamics.json
python -m nlp_analyzer --lab representation --text "" --training-corpus examples/representation_fa.txt --lab-config examples/advanced_l1_config.json --output results/l1.json
```

If your shell strips empty string arguments, use `--text demo` for the activities that do not use a query. To create an SVG PCA scatter from the embedding output: `python scripts/plot_advanced_pca.py results/embedding.json results/embedding_pca.svg`.

For a separately acquired headerless GloVe text file: `python scripts/inspect_glove.py path/to/glove.txt king queen --limit 50000 --output results/glove.json`. This loads vectors rather than training GloVe; the model file is not bundled.

## Advanced settings (JSON)

```json
{"language":"fa","advanced":{"architecture":"fasttext","dimensions":64,"window":3,"epochs":30,"min_count":1,"random_state":42,"top_k":5}}
```

- Embeddings: `architecture` = `cbow`, `skipgram`, `fasttext`; optional `analogy` = `[a,b,c]` (b − a + c), `similarity_pairs` = list of `[word1, word2, human_score]`. Human ratings must come from an independent source. OOV vectors in FastText are inferred from character n-grams, not necessarily reliable. The PCA scatter is exploratory; only the first 100 vocabulary terms are projected.
- Embedding comparison: `seeds` (default 42,43,44), `dimensions`, `window`, `epochs`, `min_count`, `test_size`. Same split per seed for all five methods. Report mean and sample SD, confusion matrices and macro F1. Explicit holdout stays fixed. Without a holdout, a stratified split is made for each seed. Do not select the best seed using test accuracy. Set `PYTHONHASHSEED=42` before launching Python for more repeatable Gensim runs; version/platform differences can remain. Timings are not deterministic.
- Sequence comparison: `batch_size`, `dimensions`, `hidden`, `max_length`, `epochs`, `patience`, `learning_rate`, `random_state`, `test_size`, `validation_size`, `pretrained_init` (false by default; true initializes trainable embeddings using fit-only Skip-gram). Run separate settings to compare batch sizes and initialization. Models share the fit/validation/test data. Padding ID 0, UNK ID 1, dynamic right padding, pack padded sequences, gradient clipping at norm 1, Adam, early stopping on validation loss. CPU only. PyTorch uses a single training thread temporarily and restores thread/RNG settings afterwards.
- Co-occurrence: `window`, `min_count`, `max_vocab`, `dimensions`, `random_state`. Count matrix remains sparse. PPMI/SVD reduces dimensionality (lossy). CSR zero entries are implicit, not discarded features. Dense preview limited to 20×20; vocabulary and shape are fully reported.
- L1/L2: use existing `representation`, `search` or `classify_compare` with `vectorizer.norm` of `l1`, `l2` or `none`. L1 uses sum of absolute feature values; L2 uses Euclidean norm. Neither is L1/L2 model regularization.

## Evaluation and limitations

Normalized exact duplicates are rejected, including cross-split matches. Near-duplicates, group-based leakage and temporal shifts still require dataset-specific controls. The new educational tokenizer normalizes NFKC, Arabic Yeh/Kaf and case, keeps internal ZWNJ and retains negations; it does not perform full Hazm morphological tokenization or repair missing half-spaces. Existing six-stage Hazm/NLTK and subword operations remain available. No GPU or network is required for the new experiments once dependencies are installed. Evaluation measures downstream classification, not a universal notion of word similarity. The small Persian fixtures demonstrate mechanics only. Full v5 integration and GUI must be verified in the actual checkout; isolated new-module tests were run separately.

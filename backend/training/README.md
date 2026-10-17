# Model adaptation

## GLiNER fine-tuning for PII detection

SRS section 3.5 (Table 3.13, *PII detection model*, and *Model adaptation*). Only the local
PII detector is adapted. The language model is never fine-tuned, and field extraction stays
rule-based.

Nothing here is imported by the application. These modules import nothing from `finbot`, so
the same files run unchanged on Google Colab.

## What is here

| Path | What it does |
|---|---|
| `gliner/dataset.py` | Generates the synthetic dataset from a fixed seed. It writes `gliner/data/{train,validation,test}.jsonl`. |
| `gliner/templates.py`, `pools.py`, `values.py` | Parallel sentence templates in English, Urdu and Roman Urdu; invented names and places; identifier generators that cannot collide with real identifiers. |
| `gliner/metrics.py` | Scores predictions as typed spans (precision, recall, F1) and as coverage (was every character of the identifier masked?), and applies the SRS 3.5 adoption rule. |
| `gliner/evaluate.py` | Scores any GLiNER model on a split, querying it exactly as the production masker does. |
| `gliner/finetune.py` | Fine-tunes the model, keeps the best checkpoint, scores it and writes the verdict. |
| `gliner/finetune_gliner.ipynb` | The Colab notebook that runs all of the above on a GPU. |
| `gliner/bundle.py` | Packs the modules, the data and the baseline into one zip for Colab, because the repository is private. |

## The dataset

| Split | Sentences | Templates | Names |
|---|---|---|---|
| train | 3,000 | 19 | 80% of the name pools |
| validation | 600 | 5 | held-out 20% |
| test | 600 | 6 | held-out 20% |

- **Languages:** every split is a third English, a third Urdu and a third Roman Urdu.
- **Unseen templates:** template *i* says the same thing in all three languages, so a test template is unseen in every language.
- **Negative examples:** some sentences contain no identifier at all, so the model also learns to leave amounts, dates, references and employer names alone.
- **Identifiers cannot belong to anyone:**
  - CNIC- and NTN-shaped numbers start with `0`, a province code no province uses;
  - IBANs start `PK00`, check digits no valid IBAN can have;
  - email addresses are on `.test`;
  - phone numbers follow the demo fixtures' `555` convention.
- **Regeneration:** `uv run python -m training.gliner.dataset` writes byte-identical files; a test checks this.

## Running it

From `backend/`:

```bash
# 1. Score the pretrained model (writes the committed baseline)
uv run python -m training.gliner.evaluate --model urchade/gliner_multi_pii-v1 \
    --local-files-only --out ../docs/evaluation/gliner-baseline.json

# 2. Optional: check the training pipeline end to end on a CPU in about a minute
uv run --group training python -m training.gliner.finetune --limit 16 --max-steps 2 \
    --local-files-only --output ../dist/gliner-smoke

# 3. Pack the bundle for Colab
uv run python -m training.gliner.bundle        # writes backend/dist/gliner-training.zip
```

Then open `gliner/finetune_gliner.ipynb` in Google Colab with a T4 GPU, upload the zip and run
the cells in order.

## Adoption rule

The fine-tuned model is adopted only if all of these hold:

- its overall typed F1 on the held-out test set is higher than the pretrained model's;
- in no language does its typed recall fall;
- in no language does its coverage fall.

Coverage is checked as well as recall because a model that labels better but masks less would
be a privacy regression. Whichever model is used, the masker still matches CNIC, NTN, IBAN,
phone and email by pattern and re-checks the masked text.

## BGE-M3 fine-tuning for retrieval

SRS section 3.5 allows BGE-M3 to be adapted "on pairs of tax questions and the provisions
that answer them", adopted only if it measurably beats the unmodified model. M4 measured a
gap: by similarity alone, the pretrained model puts the right provision in its top five for
71% of held-out Roman Urdu questions, against 100% in English and Urdu.

| Path | What it does |
|---|---|
| `bge_m3/questions.py` | Six hand-written questions per provision, each in English, Urdu and Roman Urdu. None appears in the M4 retrieval evaluation set; a test checks this. |
| `bge_m3/dataset.py` | Builds the pairs and writes `bge_m3/data/{train,validation,test,corpus}.jsonl`. Seeds 0-3 train, 4 validates, 5 tests. Training Roman Urdu questions are added again with common alternative spellings, and every training question is also paired with its provision's topic. |
| `bge_m3/evaluate.py` | Ranks each question against the provision versions in force on 30 June of its tax year, by similarity alone, and applies the adoption rule. |
| `bge_m3/finetune.py` | Fine-tunes with in-batch negatives (no text twice in a batch), keeps the checkpoint with the best validation MRR, scores it and writes the verdict. |
| `bge_m3/finetune_bge_m3.ipynb`, `bge_m3/bundle.py` | The Colab notebook, and the zip it asks for. |

From `backend/`:

```bash
uv run python -m training.bge_m3.dataset          # regenerate the pairs (byte-identical)
uv run python -m training.bge_m3.evaluate --local-files-only     --revision 5617a9f61b028005a4858fdac845db406aefb181 --out ../docs/evaluation/bge-m3-baseline.json
uv run --group training python -m training.bge_m3.finetune --limit 16 --max-steps 2     --local-files-only --output ../dist/bge-m3-smoke   # CPU check of the pipeline
uv run python -m training.bge_m3.bundle           # writes backend/dist/bge-m3-training.zip
```

### Adoption rule

On both the held-out test split and the M4 retrieval evaluation questions:

- Roman Urdu recall at 5 must rise;
- recall at 5 must not fall in English or Urdu;
- the overall reciprocal rank must not fall.

An adopted model is then pinned in FinBot and re-measured end to end with
`scripts/evaluate_retrieval.py`. Publishing it creates a new knowledge-base version,
because an index is tied to the model that embedded it.

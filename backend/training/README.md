# Model adaptation: GLiNER fine-tuning for PII detection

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

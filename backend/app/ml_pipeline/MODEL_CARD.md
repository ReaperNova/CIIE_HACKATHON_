# SecondServe ML Pipeline — Model Card (Phase 2, v1)

Date: 2026-12-16. Local fallback extraction models + dictionary.
All metrics below are from actual training runs in this repo
(`models/allergen_metrics.json`, `models/ner_metrics.json`); reproduce
with `training/download_data.py`, `training/build_dictionary.py`,
`training/train_allergen.py`, `training/train_ner.py`.

## Data (approved, commercially shippable only)

| Source | License | Used for | Rows used |
|---|---|---|---|
| TASTEset 2.0 (github.com/taisti/TASTEset-2.0) | MIT | NER training | 1,000 recipes (800 train / 100 val / 100 test) |
| 14-Allergens v2 (HF adisyonist/14-allergens-v2) | MIT (asserted; label provenance undocumented) | Allergen classifier | 294,500 raw -> 275,005 after normalized-text dedupe (0 label conflicts); split 220,004 train / 27,500 val / 27,501 test, seed 42 |
| Anna-Data Indian Culinary Dataset (HF nandhar) | CC BY 4.0 | Normalization aliases | 126 ingredients -> 959 alias entries |
| Indian Food Ingredients & Label Variants (Zenodo 18659901) | CC BY 4.0 | Normalization aliases | 2,648 rows -> 2,175 alias entries (86 ambiguous variants skipped) |

Excluded: RecipeNLG and IndicRecipeNutri (non-commercial licenses) —
no text, vocab, or labels from them in any artifact. The
14-Allergens MiniLM model was not used (no license declared).
Attribution: Anna-Data and Label Variants are CC BY 4.0; TASTEset is
MIT. See NOTICE.md.

## Allergen model

TF-IDF (word 1-2gram 30k + char_wb 3-5gram 20k) -> one-vs-rest
logistic regression (class_weight=balanced), per-allergen thresholds
tuned for F1 on validation. Held-out test (n=27,501):
**macro P 0.655 / R 0.610 / F1 0.628;
micro P 0.683 / R 0.688 / F1 0.686**.

| Allergen | Test support | Precision | Recall | F1 | Threshold |
|---|---|---|---|---|---|
| gluten | 13094 | 0.725 | 0.838 | 0.777 | 0.45 |
| crustaceans | 2219 | 0.806 | 0.594 | 0.684 | 0.85 |
| eggs | 6812 | 0.645 | 0.693 | 0.668 | 0.55 |
| fish | 4295 | 0.775 | 0.613 | 0.684 | 0.75 |
| peanuts | 739 | 0.603 | 0.493 | 0.542 | 0.9 |
| soy | 3938 | 0.596 | 0.567 | 0.581 | 0.7 |
| milk | 11286 | 0.739 | 0.769 | 0.754 | 0.45 |
| tree_nuts | 2230 | 0.593 | 0.608 | 0.601 | 0.75 |
| celery | 1241 | 0.437 | 0.518 | 0.474 | 0.8 |
| mustard | 2580 | 0.564 | 0.571 | 0.567 | 0.75 |
| sesame | 1790 | 0.583 | 0.448 | 0.506 | 0.85 |
| sulphites | 2099 | 0.542 | 0.466 | 0.501 | 0.8 |
| lupin | 325 | 0.824 | 0.794 | 0.809 | 0.9 |
| molluscs | 1499 | 0.742 | 0.570 | 0.645 | 0.85 |

Integration: model findings enter as `may_contain` with probability as
confidence, only when food/ingredients were recognised; the rule
layer wins (legumes chickpea/lentil etc. are rule-only — EU-14 has no
such labels), negation wins, and output never claims allergen-free.

## NER model

sklearn-crfsuite CRF (BIO) on TASTEset + 2,000 dictionary weak-label
Indian ingredient lines (train only). Held-out 100 recipes, exact
span match: **overall P 0.919 /
R 0.911 / F1 0.915**.

| Type | Test support | Precision | Recall | F1 |
|---|---|---|---|---|
| FOOD | 574 | 0.853 | 0.862 | 0.858 |
| PHYSICAL_QUALITY | 144 | 0.905 | 0.729 | 0.808 |
| PROCESS | 112 | 0.839 | 0.839 | 0.839 |
| QUANTITY | 524 | 0.970 | 0.985 | 0.977 |
| UNIT | 439 | 0.968 | 0.964 | 0.966 |

Integration: FOOD spans are added as candidate food items with
provenance source="model"; dictionary/rule extraction remains primary.

## Dictionary

`app/data/aliases.json`: 3,134 generated aliases (Anna-Data 959 +
Label Variants 2,175) merged under the hand-built dictionary
(hand-built wins). 126 kB.

## Artifacts and latency

| Artifact | Size |
|---|---|
| models/allergen_model.joblib | 5.6 MB |
| models/ner_model.joblib | 262 kB |
| app/data/aliases.json | 126 kB |
| **Total** | **~6.0 MB** |

Inference: ~4.1 ms per `/extract` call locally (300 calls, warm,
models loaded, this machine). Model load is lazy, once per process.
If artifacts are absent the service falls back to the deterministic
core unchanged.

## Limitations

- Allergen labels: EU-14 only from the model; chickpea/lentil/legume
  and other India-relevant allergens come from rules, not the model.
  Label provenance of 14-Allergens v2 is undocumented; empty-label
  rows conflate "none" with "unassessed". Macro F1 0.63 is a
  screening signal, not a safety decision — donor confirmation is
  always required.
- NER vocabulary is Western recipe text (TASTEset); Indian dish names
  rely on dictionary weak-labeling and the hand-built vocabulary.
- No dataset resembles donor free-text messages; performance on real
  donor messages is unmeasured. Annotating 500-1,000 donor-style
  messages as a gold test set is the top Phase 3 data task.
- Diet classification is rule-based over normalised ingredients;
  no diet-labelled training data was used.

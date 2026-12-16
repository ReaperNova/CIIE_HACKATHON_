"""Optional trained-model inference (ML Phase 2).

Models are loaded lazily and only if artifacts exist under models/.
If artifacts or sklearn are absent, every function returns empty and
the deterministic core behaves exactly as before. Model output never
overrides the rule layer: legume/negation rules win, model allergen
findings are added as may_contain with probability as confidence.
"""
import logging
import pathlib
import re

logger = logging.getLogger(__name__)

ROOT = pathlib.Path(__file__).resolve().parent
MODELS = ROOT / "models"

# dataset label -> extractor allergen vocabulary
LABEL_MAP = {
    "eggs": "egg", "peanuts": "peanut", "tree_nuts": "tree_nut",
    "crustaceans": "shellfish", "molluscs": "shellfish",
}

_cache: dict = {}

def _load(name: str):
    if name not in _cache:
        path = MODELS / name
        if not path.exists():
            _cache[name] = None
        else:
            try:
                import joblib
                _cache[name] = joblib.load(path)
            except Exception:
                logger.exception("Could not load %s. Using the rules alone.", name)
                _cache[name] = None
    return _cache[name]

def allergen_model_available() -> bool:
    return _load("allergen_model.joblib") is not None

def ner_model_available() -> bool:
    return _load("ner_model.joblib") is not None

def predict_allergens(text: str) -> list[tuple[str, float]]:
    """[(allergen, probability)] at/above tuned per-label thresholds."""
    bundle = _load("allergen_model.joblib")
    if bundle is None:
        return []
    X = bundle["vectorizer"].transform([text])
    out = []
    for model, label, threshold in zip(
            bundle["models"], bundle["labels"], bundle["thresholds"]):
        prob = float(model.predict_proba(X)[0, 1])
        if prob >= threshold:
            out.append((LABEL_MAP.get(label, label), round(prob, 3)))
    return out

def _token_features(tokens, i):
    # must mirror training/train_ner.py token_features
    w = tokens[i]
    f = {
        "bias": 1.0, "w.lower": w.lower(), "w.isdigit": w.isdigit(),
        "w.hasdigit": any(c.isdigit() for c in w),
        "w.istitle": w.istitle(), "w.isupper": w.isupper(),
        "w.suffix3": w.lower()[-3:], "w.suffix2": w.lower()[-2:],
        "w.isfrac": bool(re.fullmatch(r"\d+/\d+", w)),
        "w.isparen": w.startswith("("),
    }
    if i > 0:
        f["prev.lower"] = tokens[i-1].lower()
        f["prev.isdigit"] = tokens[i-1].isdigit()
    else:
        f["BOS"] = True
    if i < len(tokens) - 1:
        f["next.lower"] = tokens[i+1].lower()
    else:
        f["EOS"] = True
    return f

def predict_food_spans(text: str) -> list[str]:
    bundle = _load("ner_model.joblib")
    if bundle is None:
        return []
    tokens = text.split()
    if not tokens:
        return []
    feats = [_token_features(tokens, i) for i in range(len(tokens))]
    tags = bundle["crf"].predict([feats])[0]
    spans, cur = [], []
    for tok, tag in zip(tokens, tags):
        if tag == "B-FOOD":
            if cur:
                spans.append(" ".join(cur))
            cur = [tok]
        elif tag == "I-FOOD" and cur:
            cur.append(tok)
        else:
            if cur:
                spans.append(" ".join(cur))
            cur = []
    if cur:
        spans.append(" ".join(cur))
    cleaned = []
    for span in spans:
        words = [w.strip(" ,.") for w in span.split()]
        words = [w for w in words if w and w.lower() not in
                 {"veg", "non-veg", "jain", "fresh", "hot", "pm", "am", "till",
                  "until", "good", "plates", "plate", "portions", "portion"}]
        text_span = " ".join(words)
        if len(text_span) > 2 and not any(c.isdigit() for c in text_span):
            cleaned.append(text_span)
    return cleaned

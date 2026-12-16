"""Hybrid extraction aggregator.

Deterministic parsers + dictionary/rule layer, extended by trained
NER/allergen models when artifacts exist (ML Phase 2). Rules win over
models (legumes, negation); model allergen findings are may_contain. Every field carries confidence + provenance, and
the result always requires donor confirmation. Allergen output uses
contains / may_contain / none_declared / unknown — never "allergen
free", because absence of evidence is not evidence of absence.
"""

import re
from datetime import datetime

from app.ml_pipeline.dictionaries import (
    ALIASES,
    ALLERGENS,
    DAIRY,
    EGG,
    FOODS,
    JAIN_EXCLUDED,
    NON_VEG,
)
from app.ml_pipeline import model_runtime
from app.ml_pipeline.parsers import parse_location, parse_pickup_time, parse_quantity
from app.ml_pipeline.schemas import (
    AllergenFinding,
    ExtractRequest,
    ExtractResult,
    FieldProvenance,
)

_MAY_CONTAIN_RE = re.compile(
    r"may contain|traces of|processed in|shared (?:kitchen|facility)",
    re.IGNORECASE)
_VEG_RE = re.compile(r"\b(veg|vegetarian|pure veg)\b", re.IGNORECASE)
_NONVEG_RE = re.compile(r"\b(non[- ]?veg|non[- ]?vegetarian)\b", re.IGNORECASE)
_VEGAN_RE = re.compile(r"\bvegan\b", re.IGNORECASE)
_JAIN_RE = re.compile(r"\bjain\b", re.IGNORECASE)


_NEGATED_RE = re.compile(
    r"\b(?:no|without|free of)\s+([a-z ]{2,40}?)(?=,|\.|$|\band\b)",
    re.IGNORECASE)


def _negated_surfaces(text_low: str) -> set[str]:
    negated: set[str] = set()
    for m in _NEGATED_RE.finditer(text_low):
        for word in re.split(r"\s+", m.group(1).strip()):
            if word:
                negated.add(word)
        negated.add(m.group(1).strip())
    # "no onion garlic" negates both following ingredient words
    for m in re.finditer(r"\b(?:no|without)\s+([a-z]+(?:\s+[a-z]+){0,3})", text_low):
        negated.update(m.group(1).split())
    return negated


_VOCAB: dict[str, str] = {**ALIASES,
                          **{k: k for k in ALLERGENS},
                          **{k: k for k in NON_VEG | DAIRY | EGG | JAIN_EXCLUDED}}
_VOCAB_SORTED = sorted(_VOCAB, key=len, reverse=True)


def _find_mentions(text_low: str) -> dict[str, str]:
    """surface form -> canonical ingredient, longest match first."""
    mentions: dict[str, str] = {}
    negated = _negated_surfaces(text_low)
    for surface in _VOCAB_SORTED:
        if surface in negated or surface not in text_low:
            continue
        if re.search(rf"\b{re.escape(surface)}\b", text_low):
            mentions[surface] = _VOCAB[surface]
    return mentions


def extract(req: ExtractRequest) -> ExtractResult:
    text = " ".join(filter(None, [req.food_name, req.text]))
    low = text.lower()
    provenance: list[FieldProvenance] = []
    warnings: list[str] = []

    mentions = _find_mentions(low)
    ingredients = sorted(set(mentions.values()))
    if ingredients:
        provenance.append(FieldProvenance(
            field="ingredients", source="dictionary", confidence=0.9,
            evidence=", ".join(sorted(mentions))))

    foods = sorted(f for f in FOODS if re.search(rf"\b{re.escape(f)}s?\b", low))
    if req.food_name and req.food_name.lower() not in foods:
        foods = [req.food_name] + foods
    if foods:
        provenance.append(FieldProvenance(
            field="food_items", source="dictionary", confidence=0.85,
            evidence=", ".join(foods)))

    # --- allergens ---
    may_contain_context = bool(_MAY_CONTAIN_RE.search(low))
    findings: dict[str, AllergenFinding] = {}
    for surface, canonical in mentions.items():
        for allergen in ALLERGENS.get(canonical, []):
            state = "may_contain" if may_contain_context else "contains"
            existing = findings.get(allergen)
            if existing is None:
                findings[allergen] = AllergenFinding(
                    allergen=allergen, state=state, evidence=[surface],
                    confidence=0.95 if state == "contains" else 0.7)
            elif surface not in existing.evidence:
                existing.evidence.append(surface)
    # --- trained allergen model (adds may_contain only; rules win) ---
    negated = _negated_surfaces(low)
    # Gate: with no recognised ingredient, model guesses on generic
    # text would mask the honest "unknown" state — skip it then.
    model_hits = [
        (a, p) for a, p in (
            model_runtime.predict_allergens(text) if ingredients else []
        )
        if a not in negated and a not in findings
    ]
    for allergen, prob in model_hits:
        findings[allergen] = AllergenFinding(
            allergen=allergen, state="may_contain",
            evidence=[f"allergen model p={prob}"], confidence=prob)
    if model_hits:
        provenance.append(FieldProvenance(
            field="allergens_model", source="model",
            confidence=round(sum(p for _, p in model_hits) / len(model_hits), 3),
            evidence=", ".join(a for a, _ in model_hits)))

    allergens = sorted(findings.values(), key=lambda f: f.allergen)
    if allergens:
        allergen_status = ("contains" if any(f.state == "contains" for f in allergens)
                           else "may_contain")
        provenance.append(FieldProvenance(
            field="allergens", source="dictionary", confidence=0.95,
            evidence=", ".join(f.allergen for f in allergens)))
    elif ingredients:
        allergen_status = "none_declared"
        warnings.append(
            "No allergens detected in the text; this is not an "
            "allergen-free guarantee. Donor must confirm ingredients.")
    else:
        allergen_status = "unknown"
        warnings.append(
            "No ingredients recognised; allergen status unknown. "
            "Donor must declare ingredients before publishing.")

    # --- diet ---
    ingredient_set = set(ingredients)
    if ingredient_set & NON_VEG or _NONVEG_RE.search(low):
        diet = "NON_VEG"
    elif ingredient_set & EGG:
        diet = "EGG"
    elif _VEGAN_RE.search(low) and not (ingredient_set & DAIRY):
        diet = "VEGAN"
    elif ingredients or _VEG_RE.search(low) or _JAIN_RE.search(low):
        diet = "VEG" if not (ingredient_set & DAIRY) or _VEG_RE.search(low) else "VEG"
        if ingredient_set & DAIRY:
            diet = "VEG"  # dairy is vegetarian, not vegan
    else:
        diet = "UNKNOWN"
    if diet != "UNKNOWN":
        provenance.append(FieldProvenance(
            field="diet", source="diet_rules", confidence=0.9,
            evidence=diet))
    jain_suitable: bool | None = None
    if _JAIN_RE.search(low):
        jain_suitable = not (ingredient_set & JAIN_EXCLUDED) and diet in ("VEG", "VEGAN")
    elif ingredients:
        jain_suitable = not (ingredient_set & JAIN_EXCLUDED) and diet in ("VEG", "VEGAN")

    # --- trained NER model: extra FOOD spans as ingredient candidates ---
    ner_spans = [s for s in model_runtime.predict_food_spans(text)
                 if s.lower() not in negated
                 and s.lower() not in {m.lower() for m in mentions}
                 and s.lower() not in {i.lower() for i in ingredients}]
    if ner_spans:
        provenance.append(FieldProvenance(
            field="food_spans_model", source="model", confidence=0.85,
            evidence=", ".join(ner_spans)))
        for span in ner_spans:
            if span.lower() not in {f.lower() for f in foods}:
                foods.append(span)

    quantity, unit, q_evidence = parse_quantity(text)
    if quantity is not None:
        provenance.append(FieldProvenance(
            field="quantity", source="deterministic_parser",
            confidence=0.95 if unit else 0.7, evidence=q_evidence))
    pickup_time, t_evidence = parse_pickup_time(text, req.reference_time)
    if pickup_time is not None:
        provenance.append(FieldProvenance(
            field="pickup_time", source="deterministic_parser",
            confidence=0.9, evidence=t_evidence))
    location, l_evidence = parse_location(text)
    if location:
        provenance.append(FieldProvenance(
            field="location_text", source="deterministic_parser",
            confidence=0.75, evidence=l_evidence))

    confidence = (
        round(sum(p.confidence for p in provenance) / len(provenance), 3)
        if provenance else 0.0
    )
    return ExtractResult(
        food_items=foods,
        ingredients=ingredients,
        ingredient_mentions=mentions,
        allergens=allergens,
        allergen_status=allergen_status,
        diet=diet,
        jain_suitable=jain_suitable,
        quantity=quantity,
        quantity_unit=unit,
        pickup_time=pickup_time,
        location_text=location,
        confidence=confidence,
        provenance=provenance,
        warnings=warnings,
    )

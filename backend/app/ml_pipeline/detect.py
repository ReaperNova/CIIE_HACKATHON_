"""Detection-shaped adapter over the extraction pipeline (§10 contract).

For integrations that only consume an AI-detection decision. This is
TEXT detection: it verifies that donor text describes recognisable
food with identifiable ingredients/allergens/diet. It does NOT look
at photos, cannot score freshness, and never certifies food safety.

Decision logic:
- APPROVED: extraction confidence high and ingredients recognised.
- NEEDS_REVIEW: unknown/low confidence, no ingredients recognised, or
  explicit spoilage words in the text (a human must look).
- REJECTED: never issued from text alone. The status exists in the
  contract for photo pipelines; this service will not fabricate it.
"""

import re

from app.ml_pipeline.extractor import extract
from app.ml_pipeline.schemas import DetectRequest, DetectResult, ExtractRequest

_SPOILAGE_WORDS = re.compile(
    r"\b(spoiled|spoilt|rotten|mouldy|moldy|stale|expired|sour smell|"
    r"bad smell|fungus|decomposed)\b",
    re.IGNORECASE,
)
APPROVE_CONFIDENCE = 0.75


def detect(req: DetectRequest) -> DetectResult:
    text = " ".join(filter(None, [req.description, req.text])) or req.food_name
    result = extract(ExtractRequest(text=text, food_name=req.food_name))

    detected = result.food_items[0] if result.food_items else None
    food_match: bool | None = None
    if detected:
        name_low = req.food_name.lower()
        food_match = (
            detected.lower() in name_low
            or name_low in detected.lower()
            or bool(result.ingredients)
        )

    spoilage_mentioned = bool(_SPOILAGE_WORDS.search(f"{req.food_name} {text}"))

    if spoilage_mentioned:
        status = "NEEDS_REVIEW"
        reason = (
            "Donor text mentions possible spoilage; a human must review. "
            "Text detection cannot confirm or clear spoilage."
        )
    elif result.ingredients and result.confidence >= APPROVE_CONFIDENCE:
        status = "APPROVED"
        reason = (
            "Food and ingredients recognised from donor text with high "
            "confidence. Text screening only — not a freshness or "
            "food-safety certification."
        )
    elif not result.ingredients:
        status = "NEEDS_REVIEW"
        reason = (
            "No ingredients recognised from donor text; allergen/diet "
            "status unknown. Donor must declare ingredients."
        )
    else:
        status = "NEEDS_REVIEW"
        reason = (
            f"Extraction confidence {result.confidence:.2f} below "
            f"{APPROVE_CONFIDENCE}; manual review recommended."
        )

    return DetectResult(
        status=status,
        detected_food=detected,
        confidence=result.confidence,
        food_match=food_match,
        freshness_score=None,
        spoilage_flags=[],
        allergens=result.allergens,
        allergen_status=result.allergen_status,
        diet=result.diet,
        ingredients=result.ingredients,
        quantity=result.quantity,
        reason=reason,
    )

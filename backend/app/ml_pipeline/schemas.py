from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ExtractRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    food_name: str | None = None
    reference_time: datetime | None = None


class AllergenFinding(BaseModel):
    allergen: str
    state: Literal["contains", "may_contain", "unknown"]
    evidence: list[str] = []
    confidence: float


class FieldProvenance(BaseModel):
    field: str
    source: str  # deterministic_parser | dictionary | diet_rules | model
    confidence: float
    evidence: str | None = None


class ExtractResult(BaseModel):
    food_items: list[str] = []
    ingredients: list[str] = []          # canonical names
    ingredient_mentions: dict[str, str] = {}  # surface form -> canonical
    allergens: list[AllergenFinding] = []
    allergen_status: Literal["contains", "may_contain", "none_declared", "unknown"]
    diet: Literal["VEG", "VEGAN", "EGG", "NON_VEG", "UNKNOWN"]
    jain_suitable: bool | None = None
    quantity: int | None = None
    quantity_unit: str | None = None
    pickup_time: datetime | None = None
    location_text: str | None = None
    confidence: float
    provenance: list[FieldProvenance] = []
    warnings: list[str] = []
    requires_donor_confirmation: bool = True


class DetectRequest(BaseModel):
    """Detection-shaped contract (SecondServe master prompt §10).

    TEXT detection only: this pipeline reads donor text, not photos.
    It cannot judge visual freshness or spoilage.
    """

    listing_id: str | None = None
    food_name: str = Field(min_length=1, max_length=500)
    description: str | None = Field(default=None, max_length=4000)
    text: str | None = Field(default=None, max_length=4000)


class DetectResult(BaseModel):
    status: Literal["APPROVED", "NEEDS_REVIEW", "REJECTED"]
    detected_food: str | None = None
    confidence: float
    food_match: bool | None = None
    # Always null: a text pipeline cannot score photo freshness.
    freshness_score: None = None
    # Always empty: spoilage is never inferred from text alone.
    spoilage_flags: list[str] = []
    allergens: list[AllergenFinding] = []
    allergen_status: str = "unknown"
    diet: str = "UNKNOWN"
    ingredients: list[str] = []
    quantity: int | None = None
    reason: str
    model_version: str = "secondserve-ml-0.2.0"
    requires_donor_confirmation: bool = True

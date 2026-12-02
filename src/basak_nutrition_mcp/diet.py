"""Dietary pattern constraint checking (vegan, vegetarian, pescatarian, gluten-free, dairy-free)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .allergens import (
    GLUTEN_NOTE,
    MILK_NOTE,
    PENDING_REVIEW_REASON,
    PENDING_REVIEW_WARNING,
    evaluate_allergen,
    item_label,
    uses_curated_tags,
)
from .common import AnimalCategory, FoodRef, FoodSource, ToolResult
from .foods import ResolvedFood, resolve_food
from .references import cite

DietPattern = Literal["vegan", "vegetarian", "pescatarian", "gluten_free", "dairy_free"]
DietStatus = Literal["conflict", "unknown", "insufficient_information", "compatible_per_provided_data"]
OverallDietStatus = Literal["conflicts_found", "unresolved_items", "no_known_conflicts_in_provided_data"]

# animal-origin categories each pattern excludes
_EXCLUDED: dict[str, frozenset[str]] = {
    "vegan": frozenset({"meat", "poultry", "fish", "shellfish", "dairy", "egg", "honey", "other_animal"}),
    "vegetarian": frozenset({"meat", "poultry", "fish", "shellfish", "other_animal"}),
    "pescatarian": frozenset({"meat", "poultry", "other_animal"}),
    "dairy_free": frozenset({"dairy"}),
}
PATTERN_DEFINITIONS: dict[str, str] = {
    "vegan": "excludes all foods of animal origin (meat, poultry, fish, shellfish, dairy, egg, honey, other)",
    "vegetarian": "excludes meat, poultry, fish, shellfish and other slaughter by-products; allows dairy, egg, honey",
    "pescatarian": "excludes meat, poultry and other slaughter by-products; allows fish, shellfish, dairy, egg, honey",
    "gluten_free": "excludes foods declared as containing gluten (wheat implies gluten); uses the allergen engine",
    "dairy_free": "excludes milk and milk products",
}


def evaluate_pattern(food: ResolvedFood | None, pattern: str) -> tuple[DietStatus, str]:
    """Status and reason for one food and one dietary pattern. Pure and deterministic."""
    if food is None:
        return "insufficient_information", "item is not identified (no food_id or custom_food provided)"
    if pattern == "gluten_free":
        status, reason = evaluate_allergen(food, "gluten")
        mapped: dict[str, DietStatus] = {
            "known_conflict": "conflict",
            "possible_cross_contact": "unknown",
            "unknown": "unknown",
            "insufficient_information": "insufficient_information",
            "no_known_conflict": "compatible_per_provided_data",
        }
        return mapped[status], reason
    info = food.animal
    if info is None:
        return "unknown", "no animal-origin data is available for this food"
    hit: list[AnimalCategory] = [c for c in info.categories if c in _EXCLUDED[pattern]]
    if hit:
        return "conflict", f"contains animal-origin category: {', '.join(hit)}"
    if food.curation_pending_review:
        return "unknown", PENDING_REVIEW_REASON
    if info.complete:
        return "compatible_per_provided_data", "origin declaration is complete and lists no excluded category"
    return "unknown", "animal-origin declaration is not complete (composite or unverified product)"


class CheckDietaryConstraintsRequest(BaseModel):
    items: list[FoodRef] = Field(min_length=1, max_length=200)
    patterns: list[DietPattern] = Field(min_length=1, max_length=5)

    @field_validator("patterns")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("patterns contains duplicates")
        return v


class DietItemFinding(BaseModel):
    item: str
    food: FoodSource | None
    status: DietStatus
    reason: str


class PatternReport(BaseModel):
    pattern: DietPattern
    definition: str
    overall_status: OverallDietStatus
    items: list[DietItemFinding]


class CheckDietaryConstraintsResult(ToolResult):
    tool: Literal["check_dietary_constraints"] = "check_dietary_constraints"
    patterns: list[PatternReport]
    not_supported: str = (
        "Religious or certification-based diets (halal, kosher) cannot be determined from composition data "
        "and are not supported. Nutrient-based limits are checked by validate_meal_plan."
    )


def pattern_overall(statuses: list[str]) -> OverallDietStatus:
    if "conflict" in statuses:
        return "conflicts_found"
    if "unknown" in statuses or "insufficient_information" in statuses:
        return "unresolved_items"
    return "no_known_conflicts_in_provided_data"


def check_dietary_constraints(req: CheckDietaryConstraintsRequest) -> CheckDietaryConstraintsResult:
    resolved = [(ref, resolve_food(ref, require_identified=False)) for ref in req.items]
    reports: list[PatternReport] = []
    for pattern in req.patterns:
        findings: list[DietItemFinding] = []
        for i, (ref, food) in enumerate(resolved):
            status, reason = evaluate_pattern(food, pattern)
            findings.append(
                DietItemFinding(
                    item=item_label(ref, food, i),
                    food=food.source if food else None,
                    status=status,
                    reason=reason,
                )
            )
        reports.append(
            PatternReport(
                pattern=pattern,
                definition=PATTERN_DEFINITIONS[pattern],
                overall_status=pattern_overall([f.status for f in findings]),
                items=findings,
            )
        )
    notes = []
    if uses_curated_tags([food for _, food in resolved]):
        notes.append(PENDING_REVIEW_WARNING)
    if "gluten_free" in req.patterns:
        notes.append(GLUTEN_NOTE)
    if "dairy_free" in req.patterns:
        notes.append("dairy_free excludes foods of milk origin. " + MILK_NOTE)
    return CheckDietaryConstraintsResult(
        patterns=reports,
        references=cite("usda_fdc_sr_legacy", "eu_1169_2011_annex_ii"),
        warnings=[
            "Bundled animal-origin tags are project-curated classifications of food identity. "
            "'compatible_per_provided_data' is not a certification that a product meets a diet.",
            *notes,
        ],
    )

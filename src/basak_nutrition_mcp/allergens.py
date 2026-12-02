"""Allergen conflict checking.

Status vocabulary (never a boolean "safe"):

``known_conflict``           the food's data declares the allergen (directly or by implication).
``possible_cross_contact``   a precautionary ("may contain") declaration exists.
``no_known_conflict``        the food's declaration is *complete* and does not list the allergen.
``unknown``                  allergen data are missing or the declaration is not complete.
``insufficient_information`` the item was not identified (no food_id / custom_food).

``no_known_conflict`` is a statement about the *provided data*, not about clinical safety.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .common import Allergen, FoodRef, FoodSource, ToolResult
from .foods import ResolvedFood, resolve_food
from .references import cite

AllergenStatus = Literal[
    "known_conflict",
    "possible_cross_contact",
    "unknown",
    "insufficient_information",
    "no_known_conflict",
]
OverallAllergenStatus = Literal[
    "known_conflicts_found",
    "possible_cross_contact_found",
    "unresolved_items",
    "no_known_conflicts_in_provided_data",
]

SAFETY_STATEMENT = (
    "'no_known_conflict' only describes the data supplied to this tool. It does not guarantee that a food "
    "is free of an allergen: recipes change, labelling can be wrong or incomplete, and cross-contact is "
    "not always declared. This result is not a clinical safety assessment; people with food allergy "
    "should follow the advice of their allergist and check the actual product label."
)


PENDING_REVIEW_WARNING = (
    "Allergen and animal-origin tags on bundled foods are project-curated, not USDA data, and are currently "
    "PENDING dietitian review."
)
PENDING_REVIEW_REASON = (
    "bundled classification is pending dietitian review; an unlisted allergen or origin cannot be treated as absent"
)
GLUTEN_NOTE = (
    "'no_known_conflict' for gluten means only that no gluten-containing ingredient is declared in the data. It is "
    "not evidence that a food is suitable for coeliac disease: gluten cross-contact (e.g. oats, shared equipment) "
    "and gluten-free labelling thresholds (commonly 20 mg/kg) are not assessed."
)
MILK_NOTE = (
    "The 'milk' allergen refers to milk-protein allergy. Lactose intolerance is a different condition: lactose "
    "content is not modelled, and lactose-free dairy products still contain milk protein."
)


def uses_curated_tags(foods: list[ResolvedFood | None]) -> bool:
    """True if any resolved food comes from the bundled, pending-review curation."""
    return any(f is not None and f.curation_pending_review for f in foods)


def evaluate_allergen(food: ResolvedFood | None, allergen: str) -> tuple[AllergenStatus, str]:
    """Status and reason for one food and one allergen. Pure and deterministic."""
    if food is None:
        return "insufficient_information", "item is not identified (no food_id or custom_food provided)"
    info = food.allergens
    if info is None:
        return "unknown", "no allergen data is available for this food"
    contains, may = set(info.contains), set(info.may_contain)
    # wheat is a gluten-containing cereal: wheat implies gluten, but gluten does not imply wheat.
    if allergen in contains or (allergen == "gluten" and "wheat" in contains):
        via = " (wheat is a gluten-containing cereal)" if allergen == "gluten" and allergen not in contains else ""
        return "known_conflict", f"declared as containing {allergen}{via}"
    if allergen == "wheat" and "gluten" in contains:
        return "unknown", "gluten is declared but the cereal is not specified; wheat cannot be excluded"
    if allergen in may or (allergen == "gluten" and "wheat" in may):
        return "possible_cross_contact", f"precautionary 'may contain' declaration for {allergen}"
    if food.curation_pending_review:
        return "unknown", PENDING_REVIEW_REASON
    if info.complete:
        return "no_known_conflict", "declaration is complete and does not list this allergen"
    return "unknown", "allergen declaration is not complete (composite or unverified product)"


class CheckAllergensRequest(BaseModel):
    items: list[FoodRef] = Field(min_length=1, max_length=200, description="Foods/ingredients to check")
    avoid: list[Allergen] = Field(min_length=1, max_length=15, description="Allergens to screen for")

    @field_validator("avoid")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("avoid contains duplicate allergens")
        return v


class AllergenFinding(BaseModel):
    allergen: str
    status: AllergenStatus
    reason: str


class ItemAllergenReport(BaseModel):
    item: str
    food: FoodSource | None
    findings: list[AllergenFinding]


class CheckAllergensResult(ToolResult):
    tool: Literal["check_allergens"] = "check_allergens"
    overall_status: OverallAllergenStatus
    items: list[ItemAllergenReport]
    known_conflicts: list[str] = Field(description="'item: allergen' pairs with a known conflict")
    unresolved: list[str] = Field(description="'item: allergen' pairs that are unknown or insufficient")
    safety_statement: str = SAFETY_STATEMENT


def item_label(ref: FoodRef, food: ResolvedFood | None, index: int) -> str:
    if food is not None:
        return food.name
    return ref.description or f"item {index + 1}"


def overall(statuses: list[str]) -> OverallAllergenStatus:
    if "known_conflict" in statuses:
        return "known_conflicts_found"
    if "possible_cross_contact" in statuses:
        return "possible_cross_contact_found"
    if "unknown" in statuses or "insufficient_information" in statuses:
        return "unresolved_items"
    return "no_known_conflicts_in_provided_data"


def check_allergens(req: CheckAllergensRequest) -> CheckAllergensResult:
    reports: list[ItemAllergenReport] = []
    conflicts: list[str] = []
    unresolved: list[str] = []
    statuses: list[str] = []
    for i, ref in enumerate(req.items):
        food = resolve_food(ref, require_identified=False)
        label = item_label(ref, food, i)
        findings: list[AllergenFinding] = []
        for allergen in req.avoid:
            status, reason = evaluate_allergen(food, allergen)
            findings.append(AllergenFinding(allergen=allergen, status=status, reason=reason))
            statuses.append(status)
            if status == "known_conflict":
                conflicts.append(f"{label}: {allergen}")
            elif status in ("unknown", "insufficient_information"):
                unresolved.append(f"{label}: {allergen}")
        reports.append(ItemAllergenReport(item=label, food=food.source if food else None, findings=findings))
    resolved_foods = [resolve_food(ref, require_identified=False) for ref in req.items]
    notes = []
    if uses_curated_tags(resolved_foods):
        notes.append(PENDING_REVIEW_WARNING)
    if "gluten" in req.avoid or "wheat" in req.avoid:
        notes.append(GLUTEN_NOTE)
    if "milk" in req.avoid:
        notes.append(MILK_NOTE)
    return CheckAllergensResult(
        overall_status=overall(statuses),
        items=reports,
        known_conflicts=conflicts,
        unresolved=unresolved,
        references=cite("eu_1169_2011_annex_ii", "us_faster_act_2021", "usda_fdc_sr_legacy"),
        warnings=[
            "Bundled allergen tags are project-curated classifications of food identity, not label data; "
            "they are not exhaustive and exclude cross-contact.",
            *notes,
        ],
    )

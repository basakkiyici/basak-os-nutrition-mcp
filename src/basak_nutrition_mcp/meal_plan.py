"""Meal-plan validation against explicit targets and restrictions.

The tool applies **only the ranges the caller provides**; it has no hidden defaults or tolerances.
Values are compared as displayed (rounded half-up) and missing data are never counted as zero:

* a maximum exceeded by the *known* part of a total is a definitive ``above_max``;
* any other check on a total built from incomplete data is ``incomplete_data``.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .aggregate import NutrientAmounts, aggregate, to_amounts
from .allergens import GLUTEN_NOTE, MILK_NOTE, PENDING_REVIEW_WARNING, evaluate_allergen
from .common import (
    NUTRIENT_KEYS,
    NUTRIENT_UNITS,
    Allergen,
    FoodRef,
    Limitation,
    PortionAmount,
    ToolResult,
)
from .diet import DietPattern, evaluate_pattern
from .lines import ResolvedLine, build_line
from .references import cite
from .rounding import FOOD_G_DP, KCAL_DP, NUTRIENT_G_DP, NUTRIENT_MG_DP, round_half_up

CheckStatus = Literal["within_range", "below_min", "above_max", "incomplete_data"]
OverallStatus = Literal["pass", "fail", "incomplete"]
_DP = {"kcal": KCAL_DP, "g": NUTRIENT_G_DP, "mg": NUTRIENT_MG_DP}


class MealItem(BaseModel):
    food: FoodRef
    amount: PortionAmount


class Meal(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    items: list[MealItem] = Field(min_length=1, max_length=50)


class Day(BaseModel):
    label: str | None = Field(default=None, max_length=60)
    meals: list[Meal] = Field(min_length=1, max_length=12)


class NutrientRange(BaseModel):
    """An explicit inclusive range in the nutrient's own unit. At least one bound is required."""

    min: float | None = Field(default=None, ge=0)
    max: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _check(self) -> NutrientRange:
        if self.min is None and self.max is None:
            raise ValueError("a range needs min, max, or both")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must not exceed max")
        return self


class DailyTargets(BaseModel):
    """Per-day ranges. Units: kcal, g, mg (sodium)."""

    energy_kcal: NutrientRange | None = None
    protein_g: NutrientRange | None = None
    fat_g: NutrientRange | None = None
    saturated_fat_g: NutrientRange | None = None
    carbohydrate_g: NutrientRange | None = None
    sugars_g: NutrientRange | None = None
    fiber_g: NutrientRange | None = None
    sodium_mg: NutrientRange | None = None


class Restrictions(BaseModel):
    avoid_allergens: list[Allergen] = Field(default_factory=list, max_length=15)
    dietary_patterns: list[DietPattern] = Field(default_factory=list, max_length=5)


class MealPlanRequest(BaseModel):
    days: list[Day] = Field(min_length=1, max_length=14)
    daily_targets: DailyTargets = Field(default_factory=DailyTargets)
    restrictions: Restrictions = Field(default_factory=Restrictions)

    @model_validator(mode="after")
    def _needs_criteria(self) -> MealPlanRequest:
        has_targets = any(getattr(self.daily_targets, k) is not None for k in NUTRIENT_KEYS)
        if not has_targets and not (self.restrictions.avoid_allergens or self.restrictions.dietary_patterns):
            raise ValueError("provide at least one daily target or restriction to validate against")
        return self


class TargetCheck(BaseModel):
    nutrient: str
    unit: str
    value: float | None
    min: float | None
    max: float | None
    status: CheckStatus


class MealSummary(BaseModel):
    name: str
    grams: float
    nutrients: NutrientAmounts


class DayReport(BaseModel):
    day: str
    meals: list[MealSummary]
    totals: NutrientAmounts
    incomplete_nutrients: dict[str, list[str]]
    target_checks: list[TargetCheck]
    status: OverallStatus


class RestrictionFlag(BaseModel):
    day: str
    meal: str
    item: str
    status: str
    reason: str


class RestrictionCheck(BaseModel):
    check: str
    status: Literal["conflict", "unresolved", "no_known_conflict_in_provided_data"]
    flags: list[RestrictionFlag]


class MealPlanResult(ToolResult):
    tool: Literal["validate_meal_plan"] = "validate_meal_plan"
    overall_status: OverallStatus | None = None
    days: list[DayReport] = Field(default_factory=list)
    restriction_checks: list[RestrictionCheck] = Field(default_factory=list)
    status_meaning: str = (
        "pass = every stated target and restriction is satisfied by the available data; fail = at least one "
        "is definitively violated; incomplete = nothing is violated but some checks cannot be decided "
        "because data are missing. 'pass' is not a statement of clinical adequacy."
    )


def _check_value(value: float | None, rng: NutrientRange, incomplete: bool, unit: str) -> CheckStatus:
    if value is None:
        return "incomplete_data"
    shown = round_half_up(value, _DP[unit])
    if rng.max is not None and shown > rng.max:
        return "above_max"  # definitive: the known part alone already exceeds the maximum
    if incomplete:
        return "incomplete_data"
    if rng.min is not None and shown < rng.min:
        return "below_min"
    return "within_range"


def validate_meal_plan(req: MealPlanRequest) -> MealPlanResult:
    built: dict[tuple[int, int, int], ResolvedLine] = {}
    problems: list[str] = []
    for d, day in enumerate(req.days):
        for m, meal in enumerate(day.meals):
            for i, item in enumerate(meal.items):
                where = f"{day.label or f'day {d + 1}'} / {meal.name} / item {i + 1}"
                resolved, problem = build_line(item.food, item.amount, where)
                if resolved:
                    built[(d, m, i)] = resolved
                if problem:
                    problems.append(problem)
    if problems:
        return MealPlanResult(
            status="limitation",
            limitation=Limitation(
                code="item_conversion_failed",
                message="The plan was not validated because some amounts cannot be converted to grams reliably "
                "(nothing is guessed or dropped): " + "; ".join(problems),
            ),
            references=cite("usda_fdc_sr_legacy"),
        )

    day_reports: list[DayReport] = []
    for d, day in enumerate(req.days):
        day_label = day.label or f"day {d + 1}"
        day_lines = []
        meals_out: list[MealSummary] = []
        for m, meal in enumerate(day.meals):
            lines = [built[(d, m, i)].line for i in range(len(meal.items))]
            day_lines.extend(lines)
            meal_totals, _ = aggregate(lines)
            meals_out.append(
                MealSummary(
                    name=meal.name,
                    grams=round_half_up(sum(x.grams for x in lines), FOOD_G_DP),
                    nutrients=to_amounts(meal_totals),
                )
            )
        totals, missing = aggregate(day_lines)
        checks: list[TargetCheck] = []
        for key in NUTRIENT_KEYS:
            rng: NutrientRange | None = getattr(req.daily_targets, key)
            if rng is None:
                continue
            unit = NUTRIENT_UNITS[key]
            value = totals[key]
            checks.append(
                TargetCheck(
                    nutrient=key,
                    unit=unit,
                    value=None if value is None else round_half_up(value, _DP[unit]),
                    min=rng.min,
                    max=rng.max,
                    status=_check_value(value, rng, key in missing, unit),
                )
            )
        statuses = {c.status for c in checks}
        status: OverallStatus = (
            "fail"
            if statuses & {"above_max", "below_min"}
            else "incomplete"
            if "incomplete_data" in statuses
            else "pass"
        )
        day_reports.append(
            DayReport(
                day=day_label,
                meals=meals_out,
                totals=to_amounts(totals),
                incomplete_nutrients=missing,
                target_checks=checks,
                status=status,
            )
        )

    restriction_checks = _restriction_checks(req, built)

    all_status: set[str] = {r.status for r in day_reports}
    for rc in restriction_checks:
        all_status.add({"conflict": "fail", "unresolved": "incomplete"}.get(rc.status, "pass"))
    overall_status: OverallStatus = (
        "fail" if "fail" in all_status else "incomplete" if "incomplete" in all_status else "pass"
    )
    extra: list[str] = []
    if restriction_checks and any(r.food_curated for r in built.values()):
        extra.append(PENDING_REVIEW_WARNING)
    if "gluten" in req.restrictions.avoid_allergens or "gluten_free" in req.restrictions.dietary_patterns:
        extra.append(GLUTEN_NOTE)
    if "milk" in req.restrictions.avoid_allergens or "dairy_free" in req.restrictions.dietary_patterns:
        extra.append(MILK_NOTE)
    return MealPlanResult(
        overall_status=overall_status,
        days=day_reports,
        restriction_checks=restriction_checks,
        references=cite("usda_fdc_sr_legacy", "nist_si_units"),
        warnings=[
            "Only the targets and restrictions you supplied were checked; the tool applies no defaults or "
            "tolerances of its own and makes no clinical adequacy judgement.",
            "Missing nutrient data are never treated as zero (see incomplete_data).",
            *extra,
        ],
    )


def _restriction_checks(
    req: MealPlanRequest, built: dict[tuple[int, int, int], ResolvedLine]
) -> list[RestrictionCheck]:
    out: list[RestrictionCheck] = []
    checks: list[tuple[str, str, str]] = [("allergen", a, f"allergen:{a}") for a in req.restrictions.avoid_allergens]
    checks += [("diet", p, f"diet:{p}") for p in req.restrictions.dietary_patterns]
    for kind, name, label in checks:
        flags: list[RestrictionFlag] = []
        for (d, m, _i), resolved in sorted(built.items()):
            day = req.days[d]
            meal = day.meals[m]
            food = resolved.line.food
            status: str
            if kind == "allergen":
                status, reason = evaluate_allergen(food, name)
                bad = status != "no_known_conflict"
            else:
                status, reason = evaluate_pattern(food, name)
                bad = status != "compatible_per_provided_data"
            if bad:
                flags.append(
                    RestrictionFlag(
                        day=day.label or f"day {d + 1}",
                        meal=meal.name,
                        item=food.name,
                        status=status,
                        reason=reason,
                    )
                )
        hard = {"known_conflict", "conflict"}
        if any(f.status in hard for f in flags):
            agg: Literal["conflict", "unresolved", "no_known_conflict_in_provided_data"] = "conflict"
        elif flags:
            agg = "unresolved"
        else:
            agg = "no_known_conflict_in_provided_data"
        out.append(RestrictionCheck(check=label, status=agg, flags=flags))
    return out

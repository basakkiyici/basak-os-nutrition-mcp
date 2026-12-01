# Roadmap

Nothing below is implemented unless it appears in the README's "implemented" table. Items are intentions, not
commitments, and are ordered by what most improves correctness first.

## Near term (0.2.x)
- Side-by-side comparison of several BMR equations in one call (no automatic averaging or picking).
- Lean-mass based equations (Katch–McArdle, Cunningham) after primary-source verification.
- Energy-share targets (% of energy) inside `validate_meal_plan`.
- More bundled foods and measures from public-domain sources; per-food provenance checks in CI.
- Published, versioned JSON Schema for the allergen / diet vocabularies.

## Medium term
- Additional nutrients (micronutrients) with source-specific completeness handling.
- Optional Streamable HTTP transport with authentication guidance (stdio remains the default).
- Pediatric methods (BMI-for-age z-scores using WHO growth references).
- Cooking retention and yield factors from cited sources, applied only when requested.
- Localised food databases supplied by contributors with clear licenses.

## Out of scope
- Diagnosis, treatment recommendations, or any clinical decision without a qualified professional.
- Storing or processing patient records.
- Religious dietary certification (halal / kosher) from composition data alone.

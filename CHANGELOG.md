# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-02, experimental developer preview (GitHub pre-release)

### Changed before release
- Bundled foods pending dietitian review fail closed: recorded conflicts are reported, otherwise `unknown`.

### Fixed before release
- The Roza-Shizgal citation now states that its coefficients are verified by secondary sources only.

### Added
- MCP server (`basak-nutrition-mcp`, stdio) built on the official MCP Python SDK 2.x.
- Tools: `calculate_bmi`, `calculate_bmr`, `calculate_tdee`, `calculate_macros`, `calculate_food_portion`,
  `convert_portion`, `validate_meal_plan`, `check_allergens`, `check_dietary_constraints`,
  `calculate_recipe_nutrition`, plus supporting `search_foods`.
- Bundled 30-food sample from USDA FoodData Central SR Legacy (CC0) with food-specific household measures.
- Structured outputs with citations, explicit limitations and a single documented rounding policy.
- Documentation, test suite (unit, MCP-protocol and stdio integration) and CI workflows.

### Changed during the pre-publication audit
- Added `mifflin_st_jeor_unrounded` (9.99 / 4.92 coefficients printed in the Mifflin abstract) alongside the simplified form.
- Fixed rounding at exact decimal ties (float noise such as 1058.9499999999998): 519 of 451,968 audited BMR cases were 0.1 kcal low.
- `requires-python` is now `>=3.11` (the MCP SDK documents 3.11+; PyPI metadata says 3.10); compatibility claims limited to what was run.
- Bundled foods gained Turkish names, preparation state and an explicit `pending_dietitian_review` status; sugar's animal-origin
  declaration is now marked incomplete (refining aids are not determinable from composition).
- Gluten, dairy and allergen results now state that they do not imply coeliac suitability or address lactose intolerance.
- GitHub Actions pinned to commit SHAs; added independent oracle, fuzz and provenance-verification tests/scripts.

### Known limitations
- Adult-only equations; small illustrative dataset; no cooking factors; not clinically validated.

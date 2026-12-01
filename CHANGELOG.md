# Changelog

All notable changes are recorded here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0], unreleased (pending maintainer approval)

### Added
- MCP server (`basak-nutrition-mcp`, stdio) built on the official MCP Python SDK 2.x.
- Tools: `calculate_bmi`, `calculate_bmr`, `calculate_tdee`, `calculate_macros`, `calculate_food_portion`,
  `convert_portion`, `validate_meal_plan`, `check_allergens`, `check_dietary_constraints`,
  `calculate_recipe_nutrition`, plus supporting `search_foods`.
- Bundled 30-food sample from USDA FoodData Central SR Legacy (CC0) with food-specific household measures.
- Structured outputs with citations, explicit limitations and a single documented rounding policy.
- Documentation, test suite (unit, MCP-protocol and stdio integration) and CI workflows.

### Known limitations
- Adult-only equations; small illustrative dataset; no cooking factors; not clinically validated.

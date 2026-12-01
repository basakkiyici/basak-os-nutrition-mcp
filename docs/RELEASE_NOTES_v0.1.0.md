# v0.1.0: first public alpha

**Deterministic nutrition calculation and dietary validation tools for AI assistants, over MCP.**

> Alpha. Decision-support software. **Not a medical device; not clinically validated.**

## What's in this release
Ten tools plus one supporting tool, served over stdio with the official MCP Python SDK (2.x):

- `calculate_bmi`: BMI and WHO adult category
- `calculate_bmr`: Mifflin–St Jeor, Harris–Benedict revised (1984) and original (1919); adults only; no default equation
- `calculate_tdee`: BMR × explicit PAL or named conventional level; no default activity
- `calculate_macros`: Atwater-factor macro grams, adult AMDR comparison
- `calculate_food_portion` / `convert_portion`: food-specific household measures; explicit *limitation* instead of guessing
- `validate_meal_plan`: pass / fail / incomplete against ranges you supply
- `check_allergens` / `check_dietary_constraints`: conflict · cross-contact · unknown · insufficient information · no known conflict
- `calculate_recipe_nutrition`: totals, per serving, per 100 g, missing-data reporting, allergen roll-up
- `search_foods` (supporting): ids in the bundled 30-food USDA SR Legacy sample (CC0)

## Principles
Nutrient values are never invented: they come from cited data or are `null`. Missing is never zero. Allergen results
describe the *provided data* and never claim safety. Every result carries citations and a single documented rounding policy.

## Verification (at release)
- 298 automated tests (unit, MCP protocol, stdio subprocess integration), 99 % line+branch coverage
- ruff and mypy `--strict` clean; `pip-audit` clean; permissive-only runtime dependency licenses
- Tested on Python 3.11 and 3.15; CI matrix targets 3.10–3.13
- Expected values are hand-computed from published coefficients, independent of the implementation

## Known limitations
Adult-only methods · 30-food illustrative dataset with project-curated allergen tags · no cooking factors ·
no pediatric, pregnancy or clinical-condition support · not on PyPI (install from source) · Claude Desktop / Claude Code
configurations follow documented formats but were not exercised in the development environment.
See [PRIVACY_AND_LIMITATIONS.md](PRIVACY_AND_LIMITATIONS.md).

## Install
From source: see [INSTALLATION.md](INSTALLATION.md).

## Suggested repository topics
`mcp`, `model-context-protocol`, `nutrition`, `dietetics`, `healthcare`, `python`, `responsible-ai`, `nutrition-informatics`,
`allergens`, `mcp-server`

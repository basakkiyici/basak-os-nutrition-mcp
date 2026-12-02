# v0.1.0: experimental developer preview

**Deterministic nutrition calculation and dietary validation tools for AI assistants, over MCP.**

> **Experimental developer preview.** Decision-support software for developers. **Not a medical device; not clinically
> validated; not production-ready; no external adoption to report.**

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

## Verification
- 322 automated tests (unit, MCP protocol, stdio subprocess integration, seeded fuzz); line + branch coverage ≥ 99 %
- Independent exact-`Decimal` oracle comparisons: BMR (451,968 grid cases), TDEE, BMI, macros, recipe: 0 mismatches
- Bundled USDA values re-verified against the raw USDA CSV (240 values, 115 measures): 0 mismatches
- ruff and mypy `--strict` clean; `pip-audit` clean; permissive-only runtime dependency licenses; secret scan clean
- Tests pass on Python 3.11–3.14 in GitHub Actions (and 3.15 locally on an earlier commit)
- Real Claude Code session verified against the server; Claude Desktop **not** verified
- Formula sources: primary text checked for Mifflin and Harris–Benedict 1919; secondary-only for Roza–Shizgal coefficients,
  WHO thinness grades and IOM AMDR (see [scientific references](https://github.com/basakkiyici/basak-os-nutrition-mcp/blob/v0.1.0/docs/SCIENTIFIC_REFERENCES.md))
- Allergen / animal-origin tags are project-curated and **pending dietitian review**
- Bundled foods pending dietitian review never return `no_known_conflict` or `compatible_per_provided_data`: recorded conflicts are reported, everything else is `unknown`.

## Known limitations
Adult-only methods · 30-food illustrative dataset with project-curated allergen tags · no cooking factors ·
no pediatric, pregnancy or clinical-condition support · not on PyPI (install from source) · Claude Desktop integration unverified.
See [privacy and clinical limitations](https://github.com/basakkiyici/basak-os-nutrition-mcp/blob/v0.1.0/docs/PRIVACY_AND_LIMITATIONS.md).

## Install
From source (Python 3.11 or newer): see [installation instructions](https://github.com/basakkiyici/basak-os-nutrition-mcp/blob/v0.1.0/docs/INSTALLATION.md).

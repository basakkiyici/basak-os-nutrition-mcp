# BAŞAK OS Nutrition MCP

Deterministic nutrition calculation and dietary validation tools for AI assistants, served over the
[Model Context Protocol](https://modelcontextprotocol.io) (MCP).

> **Status: v0.1.0, experimental developer preview (release candidate, not yet released).**
> Research and decision-support software for developers. **Not a medical device, not clinically validated, not
> production-ready.** See [Privacy and clinical limitations](docs/PRIVACY_AND_LIMITATIONS.md).

## Why

Language models are unreliable at arithmetic and will happily invent nutrition values. This server moves the
numbers out of the model: every figure is computed by plain, tested Python from a published method or from data
with visible provenance, and anything that cannot be computed reliably comes back as an explicit
**limitation** instead of a guess.

## What is implemented in v0.1.0

| Tool | What it does |
|---|---|
| `calculate_bmi` | BMI (kg/m²) and WHO adult category (adults ≥ 18 only) |
| `calculate_bmr` | Resting energy: Mifflin–St Jeor (1990, simplified and unrounded coefficients), Harris–Benedict revised (1984) or original (1919). Adults only; equation is never defaulted |
| `calculate_tdee` | BMR × physical activity level; explicit PAL or conventional named level; no default |
| `calculate_macros` | Energy target → grams of protein / carbohydrate / fat (Atwater 4/4/9), adult AMDR comparison |
| `calculate_food_portion` | Nutrients in a portion given in grams or a **food-specific** household measure |
| `convert_portion` | Unit conversion for one food; exact for mass, recorded for household measures, flagged when derived, otherwise a limitation |
| `validate_meal_plan` | Multi-day plan vs. explicit nutrient ranges and allergen / diet restrictions → `pass` / `fail` / `incomplete` |
| `check_allergens` | Per item and allergen: `known_conflict`, `possible_cross_contact`, `unknown`, `insufficient_information`, `no_known_conflict` |
| `check_dietary_constraints` | vegan, vegetarian, pescatarian, gluten-free, dairy-free |
| `calculate_recipe_nutrition` | Totals, per serving, per 100 g, missing-data reporting, allergen roll-up |
| `search_foods` | *(supporting)* find ids in the bundled sample dataset (English or Turkish names) |

Also provided: server instructions that tell the model not to invent values, and two MCP resources
(`nutrition://foods`, `nutrition://limitations`).

### Design rules

- **Deterministic and local.** Pure functions, no network access, no files written, no telemetry, stdio transport only.
- **Missing is not zero.** A nutrient without data is `null`; totals built from partial data are flagged as lower bounds.
- **No silent defaults** for BMR equation, sex coefficient or activity level.
- **No generic portion weights.** There is no "1 cup = 240 g". Household measures come from the food's own recorded
  data or the result is a `limitation`.
- **Allergen results are about the data provided**, never a safety guarantee.
- **One rounding policy**, applied once at the output: [docs/ROUNDING.md](docs/ROUNDING.md).
- **Every result carries citations** for the method or data used.

## Verification status (what has and has not been checked)

| Area | Status |
|---|---|
| Calculation correctness vs. independent exact-decimal oracles (BMR 451,968 grid cases, TDEE, BMI, macros, recipe) | Verified, 0 mismatches |
| Formula coefficients vs. primary sources | Mifflin (both forms) and Harris–Benedict 1919: verified in primary text. Roza–Shizgal 1984 coefficients, WHO thinness grades, IOM AMDR: corroborated by secondary sources only. See [references](docs/SCIENTIFIC_REFERENCES.md) |
| Bundled USDA values vs. raw USDA CSV | All 240 values and 115 household measures match exactly |
| Allergen / animal-origin tags | **Project-curated; pending dietitian review** (unreviewed foods never return a clear result) |
| Tested Python versions | 3.11 and 3.15 (local); static type-check for 3.11–3.14; CI matrix 3.11–3.14 is **pending** (never run) |
| Claude Desktop / Claude Code integration | See [docs/INSTALLATION.md](docs/INSTALLATION.md) for the exact status |
| Clinical validation | None |

## Responsible AI positioning

The server exists to keep *numbers and safety-relevant facts out of the language model*. It returns provenance, citations,
explicit limitations, and never-"safe" allergen statuses so that an assistant can say what is known, what is unknown, and
what needs a professional. It does not diagnose, prescribe, or replace a dietitian, and it is not an authority on any
individual's allergy or condition.

## What is *not* implemented (planned or out of scope)

See [ROADMAP.md](ROADMAP.md). Notably: no pediatric methods (Schofield, BMI-for-age), no pregnancy / lactation /
clinical-condition adjustments, no micronutrients beyond sodium, fibre, sugars and saturated fat, no cooking
retention/yield factors, no halal / kosher determination, no large food database (the bundled data is a
30-food illustrative sample), no HTTP transport, not published on PyPI.

## Data

The bundled foods are a small subset of **USDA FoodData Central SR Legacy** (public domain, CC0 1.0), extracted by
[scripts/build_sample_data.py](scripts/build_sample_data.py). Allergen and animal-origin tags are project-curated
classifications and are not exhaustive. You can supply your own foods per call via `custom_food` (a cited `source` is
mandatory). No private or patient data is included: see [docs/DATA_GOVERNANCE.md](docs/DATA_GOVERNANCE.md).

## Install and run (from source)

Requires Python ≥ 3.11.

```bash
git clone https://github.com/basakkiyici/basak-os-nutrition-mcp.git
cd basak-os-nutrition-mcp
python -m venv .venv && source .venv/bin/activate
pip install .
basak-nutrition-mcp --version        # prints 0.1.0
```

The server speaks MCP over stdio; you normally let an MCP client launch it. Configuration for
**Claude Desktop** and **Claude Code** is in [docs/INSTALLATION.md](docs/INSTALLATION.md).

## Example

Input to `calculate_food_portion`:

```json
{ "food": { "food_id": "milk_whole" }, "amount": { "quantity": 1, "unit": "cup" } }
```

Result (abridged): 244 g (USDA's recorded weight of one cup of whole milk), 148.8 kcal, with
`conversion_confidence: "recorded"` and the USDA citation attached. Asking the same for ground beef, which has no
recorded cup weight, returns `status: "limitation"` and lists the units that *are* available.
All tools with real, generated input/output: [docs/EXAMPLES.md](docs/EXAMPLES.md).

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy
pytest                       # unit + MCP + stdio integration tests
pytest -m "not integration"  # unit tests only
```

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Scientific sources:
[docs/SCIENTIFIC_REFERENCES.md](docs/SCIENTIFIC_REFERENCES.md). Contributing: [CONTRIBUTING.md](CONTRIBUTING.md).
Security: [SECURITY.md](SECURITY.md).

## License

The software, documentation and project-authored data fields are licensed under the **Apache License 2.0** ([LICENSE](LICENSE),
[NOTICE](NOTICE)). The license applies only to this independent repository and **not** to the private BAŞAK OS application.

- **Software vs. data:** USDA-derived values in the bundled dataset are public domain (CC0 1.0) and remain so; the
  project-authored fields (names, curation tags, notes) are covered by Apache-2.0. See [docs/DATA_GOVERNANCE.md](docs/DATA_GOVERNANCE.md).
- **Trademarks:** Apache-2.0 §6 grants no trademark rights. This repository does not claim a trademark registration or any
  exclusive right in the names "BAŞAK OS" or "BAŞAK OS Nutrition MCP".

## Relationship to BAŞAK OS

This is an independent open-source project. It contains no code, data, or documentation from the private BAŞAK OS
application.

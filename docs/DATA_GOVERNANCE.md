# Data governance and third-party licenses

## What is in this repository
| Item | Origin | License / status |
|---|---|---|
| Source code, tests, docs | Written for this project | Apache-2.0 (see LICENSE) |
| `foods_usda_sr_legacy_sample.json` | Mechanical extract of 30 foods from USDA FoodData Central SR Legacy (April 2018 CSV release) | USDA data are public domain, CC0 1.0; citation requested and provided |
| Allergen / animal-origin tags | Project-curated classifications (`CURATION` in the build script) | Project license; not USDA data |
| Citations | Public bibliographic facts | n/a |

This project was written independently from published sources (see SCIENTIFIC_REFERENCES.md). No source code, data
table, text or test fixture was copied from the private BAŞAK OS application. The private project's top-level Markdown
specification documents were read only to align terminology and to pick one arithmetic check case (Mifflin–St Jeor,
70 kg / 170 cm / 30 y, which anyone can recompute from the published equation). The private project's application source
code and database were not opened or consulted.

## Field-by-field origin of the dataset
| Field(s) | Origin | Verified against | Redistribution |
|---|---|---|---|
| `fdc_id`, `fdc_description` | USDA FDC SR Legacy `food.csv` | raw CSV, exact | Public domain (CC0 1.0) |
| `nutrients_per_100g` (8 nutrients) | USDA `food_nutrient.csv` (nutrient ids 1008, 1003, 1004, 1258, 1005, 2000, 1079, 1093) | raw CSV, 240 values, exact | CC0 1.0 |
| `measures[].usda_amount/usda_gram_weight`, `grams_per_unit` | USDA `food_portion.csv`; `grams_per_unit = gram_weight / amount`; mass-unit rows dropped; first row kept when USDA lists a label twice; `tablespoon/teaspoon` renamed `tbsp/tsp` | raw CSV, 115 measures, exact | CC0 1.0 (derived arithmetic) |
| `measures[].volume_ml` | NIST U.S. customary volume definitions | n/a | definition |
| `turkish_name` | Project translation (not an official TürKomp/USDA name) | n/a | Project license |
| `preparation_state` | Project paraphrase of the USDA description | n/a | Project license |
| `allergens`, `animal_derived`, `curation_note`, `curation_review_status` | **Project curation**, all pending dietitian review; not USDA data | n/a | Project license |
| Synthetic examples | Documentation/test inputs written for this project (e.g. custom foods "Test bar") | n/a | Project license |

Reproduce: download the SR Legacy CSV bundle from fdc.nal.usda.gov (April 2018 release), run
`python scripts/build_sample_data.py <csv-dir> <out.json>` and `python scripts/verify_dataset_against_usda.py <csv-dir> <json>`.
USDA asks (does not require) that users list FoodData Central as the source: this is done in `NOTICE`-style attribution here,
the dataset metadata and every tool result's `references`.

## What is deliberately excluded
Patient or client records, personal health information, private clinical documentation, API keys and credentials,
proprietary datasets, the private nutrition database, private Git history, and commercial application source code.
Automated tests assert the dataset contains no patient/client/credential markers, and CI runs secret scanning.

## Runtime dependency licenses (28 packages, clean install)
All permissive: MIT (mcp, mcp-types, pydantic, anyio, jsonschema, referencing, attrs, PyJWT, …), BSD-3-Clause (starlette,
uvicorn, httpx2, click, idna, sse-starlette), Apache-2.0 (opentelemetry-api, python-multipart),
Apache-2.0 OR BSD-3-Clause (cryptography), MIT-0 (cffi), PSF-2.0 (typing_extensions). No copyleft in the runtime closure.
`pip-audit` reported no known vulnerabilities at the time of checking.

## Components needing additional approval
- **Project license** (see [LICENSE_RECOMMENDATION.md](LICENSE_RECOMMENDATION.md)): Apache-2.0 files are present but the choice and the copyright-holder identity require the owner's confirmation before publication.
- **Any future data source** (national food composition tables, e.g. TürKomp or CIQUAL) must be checked for license terms
  before inclusion; many are free to use but restrict redistribution.
- **Trademark**: "BAŞAK OS" is a private-project name; decide whether the public repository may use it and under which terms.

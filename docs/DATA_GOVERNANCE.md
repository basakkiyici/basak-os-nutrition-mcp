# Data governance and third-party licenses

## What is in this repository
| Item | Origin | License / status |
|---|---|---|
| Source code, tests, docs | Written for this project | License **pending maintainer approval** |
| `foods_usda_sr_legacy_sample.json` | Mechanical extract of 30 foods from USDA FoodData Central SR Legacy (April 2018 CSV release) | USDA data are public domain, CC0 1.0; citation requested and provided |
| Allergen / animal-origin tags | Project-curated classifications (`CURATION` in the build script) | Project license; not USDA data |
| Citations | Public bibliographic facts | n/a |

This project was written independently from published sources (see SCIENTIFIC_REFERENCES.md). No source code, data
table, text or test fixture was copied from the private BAŞAK OS application. The private project's top-level Markdown
specification documents were read only to align terminology and to pick one arithmetic check case (Mifflin–St Jeor,
70 kg / 170 cm / 30 y, which anyone can recompute from the published equation). The private project's application source
code and database were not opened or consulted.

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
- **Project license** (see [LICENSE_RECOMMENDATION.md](LICENSE_RECOMMENDATION.md)): required before any publication.
- **Any future data source** (national food composition tables, e.g. TürKomp or CIQUAL) must be checked for license terms
  before inclusion; many are free to use but restrict redistribution.
- **Trademark**: "BAŞAK OS" is a private-project name; decide whether the public repository may use it and under which terms.

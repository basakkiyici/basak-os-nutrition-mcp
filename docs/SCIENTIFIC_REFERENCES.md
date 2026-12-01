# Scientific and regulatory references

Citations are also returned inside every tool result (`references`). This page states, for each source, **how far it was
verified** (checked 2026-12-01). Software correctness (the code computes the formula it claims) is tested separately from
scientific validity (the formula is appropriate for a given person), which this project does **not** establish.

Verification legend: **PRIMARY** = the equation/value was read in the primary source text or abstract during this audit;
**SECONDARY** = corroborated only by a secondary source; **UNVERIFIED** = from memory/convention, not confirmed in this audit.

## Resting energy equations (kcal/day; weight kg, height cm, age y)
| Equation id | Formula (male / female) | Source | Status |
|---|---|---|---|
| `mifflin_st_jeor` | `10·w + 6.25·h − 5·a + 5` / `… − 161` | Mifflin MD et al. *Am J Clin Nutr* 1990;51(2):241-247, doi:10.1093/ajcn/51.2.241, [PubMed 2305711](https://pubmed.ncbi.nlm.nih.gov/2305711/) | **PRIMARY** (abstract prints this simplified sex-specific form) |
| `mifflin_st_jeor_unrounded` | `9.99·w + 6.25·h − 4.92·a + 5` / `… − 161` (from `+166·sex − 161`) | same | **PRIMARY** (abstract prints the combined regression `9.99·w + 6.25·h − 4.92·a + 166·sex − 161`) |
| `harris_benedict_original_1919` | M: `66.4730 + 13.7516·w + 5.0033·h − 6.7550·a`; F: `655.0955 + 9.5634·w + 1.8496·h − 4.6756·a` | Harris JA, Benedict FG. Carnegie Inst. Publ. 279, 1919 ([archive.org](https://archive.org/details/biometricstudyof00harruoft)); first published *PNAS* 1918;4(12):370-373, doi:10.1073/pnas.4.12.370 | **PRIMARY** (OCR text of the 1919 monograph, "Grand total men N=136" and "All women N=103") |
| `harris_benedict_revised_1984` | M: `88.362 + 13.397·w + 4.799·h − 5.677·a`; F: `447.593 + 9.247·w + 3.098·h − 4.330·a` | Roza AM, Shizgal HM. *Am J Clin Nutr* 1984;40(1):168-182, doi:10.1093/ajcn/40.1.168, [PubMed 6741850](https://pubmed.ncbi.nlm.nih.gov/6741850/) | **SECONDARY** (abstract confirms the re-evaluation but prints no coefficients; the numbers match widely published tables and Wikipedia's transcription; the full paper was not accessible) |

Study populations (from the sources): Mifflin: 498 healthy adults (247 F, 251 M), **19-78 y**, normal-weight and obese,
indirect calorimetry; the paper reports that the 1919 Harris–Benedict equations overestimated measured REE by 5 %. Harris–Benedict:
239 normal subjects (136 men, 103 women, per the 1919 monograph and the Roza & Shizgal abstract); Roza & Shizgal re-evaluated
them with 98 further subjects and reported a precision of ±14 %. The tool warns outside Mifflin's 19-78 y range and refuses ages < 18.

**Choice of equation is not made by the software.** The equations give different answers (70 kg / 170 cm / 30 y male: Mifflin
simplified 1617.5, Mifflin unrounded 1619.2, HB revised 1671.7, HB original 1677.0 kcal/day).

## Activity and total energy
| Item | Value | Source | Status |
|---|---|---|---|
| PAL definition | `PAL = TEE / BMR` | FAO/WHO/UNU. *Human energy requirements*. FAO Food & Nutrition Tech. Rep. 1; 2004, §5.3, [link](https://www.fao.org/4/y5686e/y5686e07.htm) | **PRIMARY** |
| PAL lifestyle categories | sedentary/light 1.40-1.69; active/moderately active 1.70-1.99; vigorous 2.00-2.40 (>2.40 "difficult to maintain") | same, Table 5.3 | **PRIMARY** |
| Conventional multipliers | 1.2 / 1.375 / 1.55 / 1.725 / 1.9 | Not in the FAO text (checked); common convention | **UNVERIFIED as a validated scale** |

The conventional "moderately active" 1.55 falls in FAO's "sedentary or light" band (the FAO text itself calls 1.55 "sedentary").
The tool reports both. Prefer an explicit PAL.

## Anthropometry
| Item | Source | Status |
|---|---|---|
| BMI = kg / m² | definition | n/a |
| Overweight ≥ 25, obesity ≥ 30 | WHO obesity fact sheet (who.int) | **PRIMARY** |
| Pre-obese 25-29.9; obese class I 30-34.9, II 35-39.9, III ≥ 40 | WHO TRS 894 (2000), [PubMed 11234459](https://pubmed.ncbi.nlm.nih.gov/11234459/); tables adapted from WHO on PMC | **SECONDARY** (TRS 894 full text could not be retrieved) |
| Thinness grades: severe < 16.0, moderate 16.0-16.99, mild 17.0-18.49; underweight < 18.5 | WHO NLiS states moderate+severe thinness < 17.0 and < 18.5 underweight; the three-grade split was not confirmed | **UNVERIFIED** (grade split) |
Applies to adults ≥ 18 only; the tool assigns no category otherwise. Cut-offs may differ for some populations (not modelled).

## Macronutrients
| Item | Source | Status |
|---|---|---|
| Atwater general factors 4 / 4 / 9 kcal/g (alcohol 7; fibre 2 recommended separately) | FAO Food & Nutrition Paper 77 (2003) §3.5.1, [link](https://www.fao.org/4/y5022e/y5022e04.htm) | **PRIMARY** |
| Adult AMDR: protein 10-35 %, carbohydrate 45-65 %, fat 20-35 % of energy; protein RDA 0.8 g/kg | IOM. *Dietary Reference Intakes … Macronutrients*. NAP; 2005, doi:10.17226/10490 | **SECONDARY** (primary text not machine-readable; values consistent across independent summaries) |
Carbohydrate is "by difference" (includes fibre at 4 kcal/g); alcohol energy and fibre's lower energy factor are **not** modelled.

## Food composition and units
| Item | Source | Status |
|---|---|---|
| Nutrient values per 100 g, household-measure gram weights | USDA FoodData Central, SR Legacy (April 2018, final release), CC0 1.0, [fdc.nal.usda.gov](https://fdc.nal.usda.gov/) | **PRIMARY** (all 240 values and 115 measures re-verified against the raw CSV; see PUBLICATION_REVIEW/DATA_PROVENANCE_REPORT.md) |
| Avoirdupois ounce 28.349523125 g, pound 453.59237 g, U.S. customary volumes | NIST SP 811 / Handbook 44 | Definitions (not re-fetched) |

## Allergen frameworks
| Item | Source | Status |
|---|---|---|
| EU: 14 groups (cereals containing gluten [wheat incl. spelt & khorasan, rye, barley, oats], crustaceans, eggs, fish, peanuts, soybeans, milk incl. lactose, nuts [almond, hazelnut, walnut, cashew, pecan, Brazil, pistachio, macadamia], celery, mustard, sesame, sulphur dioxide/sulphites > 10 mg/kg, lupin, molluscs) | Reg. (EU) 1169/2011 Annex II, text read via legislation.gov.uk's copy of the EU regulation as amended by Delegated Reg. 78/2014; [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2011/1169/oj) | **PRIMARY** (text); EUR-Lex itself was not retrievable by the automated check |
| US: nine major allergens: milk, eggs, fish, crustacean shellfish, tree nuts, peanuts, wheat, soybeans, sesame | FDA, [FASTER Act page](https://www.fda.gov/food/food-allergies/faster-act-sesame-ninth-major-food-allergen); Pub. L. 117-11 | **PRIMARY** |
| US gluten-free labelling threshold (20 ppm) | FDA | **UNVERIFIED** (FDA page returned 404 during the check) |
| Turkish Food Codex labelling regulation (allergen list) | Resmî Gazete 26 Jan 2017 (29960 mükerrer), amended 6 Apr 2024 | **UNVERIFIED** (regulation identified; its allergen annex not read) |

Differences that matter: the EU lists *cereals containing gluten* as a group and also celery, mustard, lupin, molluscs and sulphites;
the US lists *wheat* (not gluten as such) and has no celery/mustard/lupin/mollusc/sulphite categories in its nine. The tool's
vocabulary is the union (15 values) and keeps `wheat` separate from `gluten`. Species lists for "tree nuts" are **not**
encoded; the EU names eight nuts, the US definition differs and may change.

## Not claimed
No clinical validation study exists for this software. Statements of method describe what is *implemented*, not suitability
for any individual.

# Scientific and regulatory references

Citations are also returned inside every tool result (`references`). URLs were checked for resolution on 2026-12-01; the
two PubMed records were additionally checked against the cited authors, journal, volume and pages.

## Anthropometry and energy
| Id | Source | Used for |
|---|---|---|
| `who_bmi_2000` | WHO. *Obesity: preventing and managing the global epidemic.* WHO TRS 894. Geneva; 2000. [PubMed 11234459](https://pubmed.ncbi.nlm.nih.gov/11234459/) | Adult BMI categories (<16.0, 16.0–16.99, 17.0–18.49, 18.5–24.99, 25.0–29.99, 30.0–34.99, 35.0–39.99, ≥40) |
| `mifflin_1990` | Mifflin MD et al. *Am J Clin Nutr* 1990;51(2):241-247. [PubMed 2305711](https://pubmed.ncbi.nlm.nih.gov/2305711/) | `10·kg + 6.25·cm − 5·age + 5` (male) / `− 161` (female) |
| `roza_shizgal_1984` | Roza AM, Shizgal HM. *Am J Clin Nutr* 1984;40(1):168-182. [PubMed 6741850](https://pubmed.ncbi.nlm.nih.gov/6741850/) | Revised Harris–Benedict coefficients |
| `harris_benedict_1919` | Harris JA, Benedict FG. *A Biometric Study of Basal Metabolism in Man.* Carnegie Institution, Publ. 279, 1919 | Original Harris–Benedict coefficients |
| `fao_who_unu_2004` | FAO/WHO/UNU. *Human energy requirements.* FAO Food & Nutrition Tech. Rep. 1; 2004. [link](https://www.fao.org/4/y5686e/y5686e00.htm) | PAL lifestyle categories (1.40–1.69, 1.70–1.99, 2.00–2.40) |

Equations implemented (kcal/day; weight kg, height cm, age y):

| Equation | Male | Female |
|---|---|---|
| Mifflin–St Jeor | 5 + 10w + 6.25h − 5a | −161 + 10w + 6.25h − 5a |
| Harris–Benedict revised (1984) | 88.362 + 13.397w + 4.799h − 5.677a | 447.593 + 9.247w + 3.098h − 4.330a |
| Harris–Benedict original (1919) | 66.4730 + 13.7516w + 5.0033h − 6.7550a | 655.0955 + 9.5634w + 1.8496h − 4.6756a |

Hand-computed golden values for 70 kg / 170 cm / 30 y are in `tests/test_energy.py`.

**Conventional activity multipliers** (sedentary 1.2, lightly active 1.375, moderately active 1.55, very active 1.725,
extra active 1.9) are widely used but are *not* taken from a primary validated PAL scale; the tool says so in its output
and also reports the FAO/WHO/UNU category for the resulting PAL. Note that conventional "moderately active" (1.55) falls
in FAO's 1.40–1.69 "sedentary or light" band. Prefer an explicit PAL.

## Macronutrients
| Id | Source | Used for |
|---|---|---|
| `atwater_general_factors` | FAO. *Food energy: methods of analysis and conversion factors.* FAO Food & Nutrition Paper 77; 2003. [link](https://www.fao.org/4/y5022e/y5022e00.htm) | 4 / 4 / 9 kcal per g |
| `iom_dri_macronutrients_2005` | Institute of Medicine. *DRI for Energy, Carbohydrate, Fiber, Fat, Fatty Acids, Cholesterol, Protein, and Amino Acids.* NAP; 2005. doi:10.17226/10490 (the publisher's site blocks automated link checks; the DOI handle was confirmed to resolve) | Adult AMDR: protein 10–35 %, carbohydrate 45–65 %, fat 20–35 % of energy; protein RDA 0.8 g/kg (mentioned in a warning) |

## Food data and units
| Id | Source | Used for |
|---|---|---|
| `usda_fdc_sr_legacy` | USDA ARS. *FoodData Central, SR Legacy (April 2018).* CC0 1.0. [link](https://fdc.nal.usda.gov/) | Nutrient values per 100 g and household-measure gram weights |
| `nist_si_units` | NIST SP 811 / Handbook 44 | Exact oz, lb and U.S. customary volume definitions |

## Allergens
| Id | Source | Used for |
|---|---|---|
| `eu_1169_2011_annex_ii` | Regulation (EU) No 1169/2011, Annex II. [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2011/1169/oj) | 14 allergen groups |
| `us_faster_act_2021` | FASTER Act of 2021, Pub. L. 117-11, 135 Stat. 262. [govinfo](https://www.govinfo.gov/content/pkg/PLAW-117publ11/html/PLAW-117publ11.htm) | US major allergens including sesame |

The vocabulary is the union of the EU list and US list; `wheat` is separate from `gluten` and implies it.

## Not claimed
No clinical validation study exists for this software. Statements of method are statements about what is *implemented*,
not about suitability for any individual.

"""Registry of scientific and regulatory sources cited by the tools.

Every result carries the full citation objects for the methods it used, so a downstream
assistant can attribute the calculation. Only sources that were checked are listed here;
see docs/SCIENTIFIC_REFERENCES.md for notes on each.
"""

from __future__ import annotations

from pydantic import BaseModel


class Citation(BaseModel):
    """A scientific, regulatory or data source."""

    id: str
    citation: str
    url: str | None = None


_ALL: tuple[Citation, ...] = (
    Citation(
        id="mifflin_1990",
        citation="Mifflin MD, St Jeor ST, Hill LA, Scott BJ, Daugherty SA, Koh YO. A new predictive "
        "equation for resting energy expenditure in healthy individuals. Am J Clin Nutr. "
        "1990;51(2):241-247. doi:10.1093/ajcn/51.2.241",
        url="https://pubmed.ncbi.nlm.nih.gov/2305711/",
    ),
    Citation(
        id="roza_shizgal_1984",
        citation="Roza AM, Shizgal HM. The Harris Benedict equation reevaluated: resting energy "
        "requirements and the body cell mass. Am J Clin Nutr. 1984;40(1):168-182. "
        "(Coefficients corroborated by secondary sources only; not verified against the primary text.)",
        url="https://pubmed.ncbi.nlm.nih.gov/6741850/",
    ),
    Citation(
        id="harris_benedict_1919",
        citation="Harris JA, Benedict FG. A Biometric Study of Basal Metabolism in Man. "
        "Carnegie Institution of Washington, Publication No. 279. 1919. (Equations first published in: Harris JA, "
        "Benedict FG. A biometric study of human basal metabolism. Proc Natl Acad Sci USA. 1918;4(12):370-373. "
        "doi:10.1073/pnas.4.12.370)",
        url="https://archive.org/details/biometricstudyof00harruoft",
    ),
    Citation(
        id="who_bmi_2000",
        citation="World Health Organization. Obesity: preventing and managing the global epidemic. "
        "Report of a WHO Consultation. WHO Technical Report Series 894. Geneva: WHO; 2000. "
        "(Overweight/obesity cut-offs corroborated by secondary tables; thinness sub-grades not verified "
        "against the primary text.)",
        url="https://pubmed.ncbi.nlm.nih.gov/11234459/",
    ),
    Citation(
        id="fao_who_unu_2004",
        citation="FAO/WHO/UNU. Human energy requirements. Report of a Joint FAO/WHO/UNU Expert "
        "Consultation (Rome, 17-24 October 2001). FAO Food and Nutrition Technical Report "
        "Series 1. Rome: FAO; 2004. (Table 5.3: classification of lifestyles by PAL.)",
        url="https://www.fao.org/4/y5686e/y5686e07.htm",
    ),
    Citation(
        id="atwater_general_factors",
        citation="Atwater general energy conversion factors (protein 4, carbohydrate 4, fat 9 "
        "kcal/g). See FAO. Food energy: methods of analysis and conversion factors. FAO Food and "
        "Nutrition Paper 77. Rome: FAO; 2003. (Section 3.5.1, Atwater general factor system.)",
        url="https://www.fao.org/4/y5022e/y5022e00.htm",
    ),
    Citation(
        id="iom_dri_macronutrients_2005",
        citation="Institute of Medicine. Dietary Reference Intakes for Energy, Carbohydrate, Fiber, "
        "Fat, Fatty Acids, Cholesterol, Protein, and Amino Acids. Washington, DC: The National "
        "Academies Press; 2005. (Acceptable Macronutrient Distribution Ranges, adults; values corroborated by "
        "secondary sources, primary text not accessible for automated checking.)",
        url="https://www.nationalacademies.org/publications/10490",
    ),
    Citation(
        id="usda_fdc_sr_legacy",
        citation="U.S. Department of Agriculture, Agricultural Research Service. FoodData Central, "
        "SR Legacy (April 2018). Public domain (CC0 1.0).",
        url="https://fdc.nal.usda.gov/",
    ),
    Citation(
        id="eu_1169_2011_annex_ii",
        citation="Regulation (EU) No 1169/2011 of the European Parliament and of the Council on the "
        "provision of food information to consumers, Annex II (substances causing allergies or "
        "intolerances).",
        url="https://eur-lex.europa.eu/eli/reg/2011/1169/oj",
    ),
    Citation(
        id="us_faster_act_2021",
        citation="Food Allergy Safety, Treatment, Education, and Research (FASTER) Act of 2021, "
        "Pub. L. 117-11, 135 Stat. 262 (adds sesame as the ninth major food allergen).",
        url="https://www.govinfo.gov/content/pkg/PLAW-117publ11/html/PLAW-117publ11.htm",
    ),
    Citation(
        id="nist_si_units",
        citation="NIST Special Publication 811 / NIST Handbook 44 Appendix C: exact definitions of "
        "avoirdupois ounce, pound and U.S. customary volume units.",
        url="https://www.nist.gov/pml/special-publication-811",
    ),
)

REFERENCES: dict[str, Citation] = {c.id: c for c in _ALL}


def cite(*ids: str) -> list[Citation]:
    """Return the citation objects for ``ids`` (raises ``KeyError`` for an unknown id)."""
    return [REFERENCES[i] for i in ids]

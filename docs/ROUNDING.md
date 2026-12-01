# Units and rounding policy

Calculations run in full double precision. Values are rounded **once**, at the output boundary, using
**round-half-up on the shortest decimal representation** (so `2.675 → 2.68`, unlike binary-float `round()`;
`2.5 → 3`, unlike banker's rounding). Per-item values are rounded independently, so displayed parts may differ from a
displayed total by the last digit; totals are computed from unrounded parts.

| Quantity | Unit | Decimals |
|---|---|---|
| BMI | kg/m² | 1 |
| Energy | kcal, kJ (1 kcal = 4.184 kJ) | 1 |
| Nutrient mass | g | 2 |
| Sodium | mg | 1 |
| Food mass | g | 2 |
| Percent of energy | % | 1 |
| Conversion factor (`convert_portion`) | unit | 4 |

Rules:
- Height is **centimetres**, body mass **kilograms**, age **years**. Heights below the allowed minimum are rejected, which
  catches metres entered as centimetres.
- Classification (BMI category) uses the **unrounded** value. If the rounded value reaches a cut-off that the unrounded
  value does not, a warning says so.
- Range checks in `validate_meal_plan` compare the **displayed (rounded)** value to the caller's range, inclusive at
  both ends, so the verdict always matches what the user sees.
- Mass units use exact definitions (avoirdupois oz = 28.349523125 g, lb = 453.59237 g). Volume units are
  **U.S. customary** (cup = 236.5882365 mL, not the 240 mL "label" cup).
- PAL and equation inputs are echoed unrounded.

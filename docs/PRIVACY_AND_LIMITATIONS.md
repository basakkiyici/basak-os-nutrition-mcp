# Privacy and clinical limitations

## Not a medical device
This software is informational decision-support for developers and trained professionals. It is **not** a medical
device, has **not** been clinically validated, and has not been reviewed by any regulator. It must not be the sole basis
for any clinical, dietary-prescription, or allergen-safety decision.

## Privacy
- Runs locally over stdio. No network connections, telemetry, analytics, or file writes.
- The server keeps no state between calls and stores nothing.
- Tool inputs pass through your MCP host and its language model; **that** path is governed by the host's privacy terms,
  not this project. Do not send identifying health information through any tool you do not need to: the tools need only
  numbers (weight, height, age, sex coefficient, foods), never names or identifiers.
- Do not paste patient records into issues, pull requests, or tests.

## Calculation limitations
- Adults only (≥ 18 y) for BMR/TDEE/BMI categories. Not valid for pregnancy, lactation, oedema, amputation, acute illness
  or other conditions that change body composition or energy needs.
- Predictive equations are population estimates; individual error can be large.
- BMI is a screening indicator; cut-offs may be inappropriate for some populations and body compositions.
- No cooking retention or yield factors. Values are for foods as entered.
- Nutrients covered: energy, protein, fat, saturated fat, carbohydrate, sugars, fibre, sodium.

## Allergen and dietary limitations
- `no_known_conflict` / `compatible_per_provided_data` mean only that the supplied data do not list a problem.
  They are never a guarantee. Recipes change, labels can be wrong, cross-contact is often undeclared.
- Bundled tags are project-curated classifications of food identity, not label data, and are not exhaustive.
- `unknown` and `insufficient_information` must be surfaced to the end user, not hidden.
- **Coeliac disease:** no declared gluten ingredient is *not* evidence that a food suits someone with coeliac disease. Cross-contact
  (e.g. oats, shared equipment) and gluten-free labelling thresholds are not assessed.
- **Milk:** the `milk` allergen means milk-*protein* allergy. Lactose intolerance is a different condition; lactose content is not
  modelled, and lactose-free dairy still contains milk protein.
- **Fail-closed while unreviewed:** Bundled foods pending dietitian review never return `no_known_conflict` or `compatible_per_provided_data`: recorded conflicts are reported, everything else is `unknown`.
- **Review status:** every bundled allergen / animal-origin tag is **pending dietitian review**. Tags are project-curated and are
  not USDA data.
- Religious certification (halal / kosher) is out of scope.

## Data limitations
- The bundled dataset is a 30-food illustrative sample (USDA SR Legacy, April 2018, the final release of that data type). It is not a substitute for a complete,
  locally appropriate, current food composition database.
- `custom_food` values are only as good as their cited `source`; they are marked `user_supplied` in every result.

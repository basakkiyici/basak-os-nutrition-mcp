# License recommendation (not finalized)

No license has been applied. This is a recommendation for the maintainer to decide.

| | MIT | Apache-2.0 |
|---|---|---|
| Permissive, commercial use allowed | Yes | Yes |
| Length / simplicity | ~170 words | Longer, boilerplate-heavy |
| Express patent grant from contributors | No (implicit at best) | **Yes**, with patent-retaliation clause |
| Explicit contribution terms (inbound = outbound) | Implicit | **Section 5** |
| Trademark clause | None | **Section 6**: no trademark rights granted |
| Change notices / NOTICE file | No | Required for modified files / NOTICE |
| Compatibility with GPLv3 | Yes | Yes (not with GPLv2) |
| Ecosystem fit | MCP Python SDK and pydantic are MIT | Common for health / infra projects |

## Recommendation: **Apache-2.0**
1. The maintainer also runs a private commercial product under the same brand. Apache-2.0's trademark clause makes it
   explicit that the open-source license does not grant rights to the BAŞAK OS name.
2. The explicit patent grant and contribution terms reduce legal ambiguity for future contributors and adopters in a
   health-adjacent domain.
3. All runtime dependencies are MIT / BSD / Apache-2.0 and are compatible.

MIT would also be acceptable if maximum simplicity is preferred; its main weakness here is the missing patent and trademark language.

## Steps once approved (not yet done)
1. Add `LICENSE` (Apache-2.0 text) and, if desired, a `NOTICE` file crediting USDA FoodData Central.
2. Add `license = "Apache-2.0"` and `license-files = ["LICENSE", "NOTICE"]` to `pyproject.toml`; update the README license section.
3. Remove the "license pending" language from README, CONTRIBUTING and DATA_GOVERNANCE.

This is not legal advice; consider a lawyer's review if the project may later be commercialized.

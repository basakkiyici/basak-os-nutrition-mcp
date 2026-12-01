# License recommendation

**Status: Apache-2.0 files are prepared but the decision is awaiting the owner's explicit confirmation.** If the owner does not
confirm, drop the commit titled "PROPOSED: Apache-2.0" and the repository reverts to no license (all rights reserved).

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

## What the proposed commit contains
`LICENSE` (unmodified official Apache-2.0 text, SHA-256 `cfc7749b…c523d30`), `NOTICE` (USDA attribution; copyright line
"Copyright 2026 basakkiyici"), `license`/`license-files` in `pyproject.toml`, README license section, CONTRIBUTING wording.

## Must be confirmed by the owner before publication
1. **Copyright holder and ownership.** The NOTICE names the GitHub account. Confirm the legal name to use, and confirm that no employer,
   university, funder or co-author holds rights in this work (check any applicable IP policy). Note that substantial parts of
   this code were written with an AI assistant; the copyright treatment of AI-assisted code varies by jurisdiction.
2. **Apache-2.0 vs MIT** (this document recommends Apache-2.0).
3. **License of the project-authored data fields** (Turkish names, curation tags): currently Apache-2.0 with the rest of the repo.
4. **Trademark:** Apache-2.0 §6 grants no trademark rights; it neither creates a trademark nor registers one.

This is not legal advice; consider a lawyer's review if the project may later be commercialised.

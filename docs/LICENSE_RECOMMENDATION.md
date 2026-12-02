# License recommendation

**Status: decided.** The project is licensed under Apache-2.0. The owner, Başak Kıyıcı, confirmed ownership of or the
necessary rights to this work before publication. The comparison below records why.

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

## What was applied
`LICENSE` (unmodified official Apache-2.0 text), `NOTICE` (copyright line "Copyright 2026 Başak Kıyıcı"; USDA attribution),
`license`/`license-files` in `pyproject.toml`, README license section, CONTRIBUTING wording.

## Scope
- Apache-2.0 covers the software, documentation and original project-authored data fields (Turkish names, curation tags)
  to the extent the owner holds rights in them. Substantial parts of this work were written with an AI assistant; the
  copyright treatment of AI-assisted work varies by jurisdiction.
- Third-party data and software keep their own terms and attribution requirements (see NOTICE and DATA_GOVERNANCE.md).
- Apache-2.0 section 6 grants no trademark rights, and no trademark registration is claimed.

This is not legal advice.

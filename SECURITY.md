# Security Policy

## Scope
This server runs locally over stdio, performs no network access, reads only its packaged data file and writes nothing.
Relevant security concerns are therefore: malicious or malformed tool input, dependency vulnerabilities, and supply-chain
integrity of releases.

## Reporting a vulnerability
Please use **GitHub private vulnerability reporting** (repository → *Security* → *Report a vulnerability*). Do not open a
public issue for a vulnerability. We aim to acknowledge reports within 7 days. This is a small volunteer project; no
bounty is offered.

## Safety-relevant defects
A calculation or allergen/diet result that is wrong in a way that could mislead a user is treated like a security issue:
report it privately first if it could plausibly cause harm, otherwise open a normal issue with a reproducible input.

## Supported versions
Only the latest released minor version receives fixes.

## What we do
- Dependencies audited with `pip-audit` in CI; secret scanning in CI.
- Inputs validated with Pydantic, with explicit numeric bounds; NaN / infinity are rejected.
- No `eval`, shell execution, dynamic imports, or file paths derived from input.

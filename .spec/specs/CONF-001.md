<!-- axiloom-spec-sync: key=CONF-001 type=conformance state=deprecated rev_no=2 rev_id=rev_yy2cr4fbwdxtoqwarnjlqazree -->

> **Key:** `CONF-001` · **Type:** `conformance` · **State:** `deprecated` · **Support:** `supported` · **Revision:** `r2` (`rev_yy2cr4fbwdxtoqwarnjlqazree`)
> **Grounded On:** [SPEC-001](./SPEC-001.md)

# CONF-001: Legacy Python Conformance Suite (Deprecated — Superseded by CONF-002)

Status: Deprecated (superseded by pure Go stdlib conformance suites CONF-002 and CONF-003 under ADR-003).

Historical scope (preserved at Git archive commit 2ed7db6):
- Verified legacy Python stdlib implementations of SPEC-001 and SPEC-003 via `python3 -m unittest discover -s tests` (offline, zero live calls):
  - `tests/test_gates.py`: runtime-plane, case validation, resolver, word-choice, and case-samples gates.
  - `tests/test_core_skills.py`: skill discovery, runtime isolation, and Skillfile lockfile ownership guards.
  - `tests/test_profile_packages.py`: writer profile manifest schema and CORE.md byte-copy parity.
  - `tests/test_fixtures.py`: offline SHA-256 fixture verification and unsafe-path refusal.

All Python test suites were removed under ADR-003 and replaced by the pure Go stdlib `-race` conformance suites in CONF-002 and CONF-003 executed by TOOL-006 (`semcore`).

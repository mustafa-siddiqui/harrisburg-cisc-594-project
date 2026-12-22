# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Implementation plans (`docs/implementation-plan.md`, `docs/v1-implementation-plan.md`), risk register (`docs/risks.md`), development workflow (README), and a PR template.

### Removed
- `main.py` smoke script, which deleted `data/transactions.json` whenever it ran.
- Unused duplicate validator `src/application/validator.py` and its 11 tests (the application uses `src/domain/validator.py`).

## [0.0.0] - 2026-11-20

### Added
- v0 baseline imported from the CISC 593 project: record, list, and delete transactions; balance; category and monthly analytics; JSON storage; Flask JSON API; 149 tests.

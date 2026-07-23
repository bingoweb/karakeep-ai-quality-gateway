# Changelog

All notable changes to this project are documented here.

## [Unreleased]

### Added

- Public, generalized Karakeep AI quality gateway.
- Strict internal tag and summary schemas.
- Turkish-aware slugging with foreign ASCII-`I` preservation.
- Existing-list category extraction and instructional-placeholder filtering.
- Constrained existing-category/new-category decision.
- Mechanical normalization of accidental prefixes and separators.
- Summary validation with `(QW)` and optional `(GEM)` suffixes.
- Idempotent systemd list automation.
- Docker Compose example, hardened systemd units, install/check scripts.
- English and Turkish documentation.
- 24 unit tests and GitHub Actions workflow.

### Validation reference

The originating production implementation completed:

- 18 gateway unit tests;
- 2 automation unit tests;
- 4/4 real-record existing-list matches;
- zero new-list risk in the reference sample;
- a 129-word, 10-sentence `(QW)` summary regression;
- zero redundant membership writes after the idempotency fix.

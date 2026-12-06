# Changelog

All notable changes to this project are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows
[SemVer](https://semver.org/).

## [0.1.0] - 2026-12-06

### Added
- Per-order execution cost from fills: delay, market impact (vs arrival), fees,
  implementation shortfall and slippage vs interval VWAP.
- Notional-weighted summaries overall, by symbol or by side.
- `slipcheck` CLI with text and JSON output, `--top` worst orders and a
  `--fail-above` gate for CI or monitoring.
- Example dataset `examples/fills.csv`.

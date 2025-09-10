Test Suite Organization

- Core groups to run selectively:
  - Unit: `tests/unit/`
  - Integration: `tests/integration/`
  - Scripts: `scripts/` (legacy integration tests)
  - Config: `config/` (configuration loader and YAML)

How to run subsets

- Unit tests: `pytest tests/unit -q`
- Integration tests: `pytest tests/integration -q`
- Config tests: `pytest config -q`
- Single file or test: `pytest tests/integration/test_returns_live_adjustment.py::TestReturnsLiveAdjustment::test_quick_returns_uses_live_price_when_available -q`

Notes

- Existing tests have been placed under logical folders without renaming import paths.
- You can still run the full suite with `pytest -q`, but subsets keep context and runtime smaller.

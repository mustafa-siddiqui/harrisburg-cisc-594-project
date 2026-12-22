.PHONY: test test-verbose check install install-dev clean

PYTHON ?= python3
COVERAGE_MIN := 85

# Run all tests (unit, integration, system)
test:
	$(PYTHON) -m pytest

# Run all tests with verbose output
test-verbose:
	$(PYTHON) -m pytest -v

# Merge gate (README, "Development workflow"): all tests must pass and line
# coverage of src/ (test files excluded) must be at least $(COVERAGE_MIN)%.
check:
	$(PYTHON) -m pytest --cov --cov-report=term-missing --cov-fail-under=$(COVERAGE_MIN)

# Install runtime dependencies into the active virtual environment
install:
	$(PYTHON) -m pip install -r requirements.txt

# Install runtime + development (test) dependencies
install-dev:
	$(PYTHON) -m pip install -r requirements-dev.txt

# Remove caches and bytecode
clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	rm -rf .pytest_cache .coverage htmlcov .hypothesis

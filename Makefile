PROFILE ?= personal
PYTHON ?= $(if $(shell command -v python 2>/dev/null),python,python3)

ifneq ($(shell command -v uv 2>/dev/null),)
  RUNNER ?= uv run
else ifneq ($(wildcard Pipfile),)
  ifneq ($(shell command -v pipenv 2>/dev/null),)
    RUNNER ?= pipenv run
  else
    RUNNER ?=
  endif
else
  RUNNER ?=
endif

.PHONY: help dry-run install doctor verify lint test bdd cleanroom

help:
	@printf 'Targets:\n'
	@printf '  dry-run     Preview dotfiles install (PROFILE=%s)\n' '$(PROFILE)'
	@printf '  install     Install dotfiles (PROFILE=%s)\n' '$(PROFILE)'
	@printf '  doctor      Run dotfiles-doctor\n'
	@printf '  verify      Run dotfiles-verify\n'
	@printf '  lint        Run ruff, mypy, skills, leak, LF, and axiom checks\n'
	@printf '  test        Run pytest unit/integration tests\n'
	@printf '  bdd         Run behave BDD scenarios\n'
	@printf '  cleanroom   Run hermetic process clean-room verification\n'

dry-run:
	./install.sh --profile "$(PROFILE)" --dry-run

install:
	./install.sh --profile "$(PROFILE)"

doctor:
	./bin/dotfiles-doctor

verify:
	./bin/dotfiles-verify

lint:
	$(RUNNER) ruff check scripts tests
	$(RUNNER) mypy .
	$(RUNNER) $(PYTHON) scripts/check_skills.py --strict
	$(RUNNER) $(PYTHON) scripts/check_leaks.py
	$(RUNNER) $(PYTHON) scripts/check_lf.py
	$(RUNNER) $(PYTHON) scripts/check_axioms.py

test:
	$(RUNNER) pytest -v

bdd:
	$(RUNNER) behave tests/features

cleanroom:
	$(PYTHON) scripts/cleanroom.py test --mode process --json

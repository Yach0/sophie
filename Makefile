PROJECT_DIRS := sophie_bot src
DASHBOARD_DIR := dashboard
BUN ?= bun

# Export PYTHONPATH to support git worktrees and local ass-tg/stfu-tg development.
# Local library paths are prepended so imports resolve from libs/ before site-packages.
PYTHONPATH_ENTRIES := $(CURDIR)
ifneq ($(wildcard $(CURDIR)/libs/ass),)
PYTHONPATH_ENTRIES := $(CURDIR)/libs/ass:$(PYTHONPATH_ENTRIES)
endif
ifneq ($(wildcard $(CURDIR)/libs/stf),)
PYTHONPATH_ENTRIES := $(CURDIR)/libs/stf:$(PYTHONPATH_ENTRIES)
endif
export PYTHONPATH := $(PYTHONPATH_ENTRIES)

# Use uv for package management - no need for explicit environment path
PYTHON := "uv"
ASS_PATH = $(shell uv run python -c "import ass_tg as _; print(_.__path__[0])" 2>/dev/null)


# Use uv run for pybabel
PYBABEL := uv run pybabel

LOCALES_DIR := $(CURDIR)/locales
ALLURE_RESULTS_DIR ?= $(if $(XDG_STATE_HOME),$(XDG_STATE_HOME),$(HOME)/.local/state)/sophie/allure-results$(CURDIR)


all: fix_code_style locale test_all dashboard_build
commit: fix_code_style test_code_style test_codeanalysis run_tests gen_wiki
	$(MAKE) api
	$(MAKE) dashboard_build
	$(MAKE) dashboard_check migrate_status
test_all: test_code_style test_codeanalysis run_tests dashboard_check
locale: extract_lang update_lang compile_lang dashboard_locale

.PHONY: all commit test_all setup dev_dashboard dashboard_install dashboard_check dashboard_build dashboard_locale gen_openapi api

setup: dashboard_install
	uv sync --locked
	$(MAKE) compile_lang
	cd $(DASHBOARD_DIR) && $(BUN) run i18n:compile

dashboard_install:
	cd $(DASHBOARD_DIR) && $(BUN) install --frozen-lockfile

dev_dashboard: dashboard_install
	cd $(DASHBOARD_DIR) && $(BUN) run dev

dashboard_check: dashboard_install
	cd $(DASHBOARD_DIR) && $(BUN) run check

dashboard_build: dashboard_install
	cd $(DASHBOARD_DIR) && $(BUN) run build

dashboard_locale: dashboard_install
	cd $(DASHBOARD_DIR) && $(BUN) run i18n:extract && $(BUN) run i18n:compile

.PHONY: spam_model

spam_model:
	uv run python sophie_bot/utils/spam_classifier.py

dev_discord:
	MODE=discord uv run python -m sophie_bot

# Development with hot-reload
dev_bot:
	@echo "Starting bot with hot-reload..."
	DEV_RELOAD=true MODE=bot uv run python -m sophie_bot

dev_rest:
	@echo "Starting REST API with hot-reload..."
	DEV_RELOAD=true MODE=rest uv run python -m sophie_bot

dev_scheduler:
	@echo "Starting scheduler with hot-reload..."
	DEV_RELOAD=true MODE=scheduler uv run python -m sophie_bot

fix_code_style:
	uv run python -m pycln $(PROJECT_DIRS) tests tools -a
	uv run ruff check $(PROJECT_DIRS) tests tools --fix
	uv run ruff format $(PROJECT_DIRS)

test_code_style:
	uv run python -m pycln $(PROJECT_DIRS) tests tools -a -c
	uv run ruff format $(PROJECT_DIRS) --check
	uv run ruff check $(PROJECT_DIRS) tests tools

test_codeanalysis:
	uv run ty check
	uv run pyrefly check

run_tests:
	uv run python -m pytest tests/ -v --alluredir="$(ALLURE_RESULTS_DIR)" -n auto

# Locale

new_lang:
	$(PYBABEL) init -i "$(LOCALES_DIR)/sophie.pot" -d "$(LOCALES_DIR)" -D sophie -l "$(LANG)"

extract_lang:
	$(PYBABEL) extract -k "pl_:1,2" -k "p_:1,2" -k "l_:1" \
	--add-comments="NOTE: " -o "$(LOCALES_DIR)/bot.pot" --no-location --sort-by-file --no-wrap $(PROJECT_DIRS)

	$(PYBABEL) extract -k "pl_:1,2" -k "p_:1,2" -k "l_:1" \
	--add-comments="NOTE: " -o "$(LOCALES_DIR)/ass.pot" --omit-header --no-location --sort-by-file --no-wrap "$(ASS_PATH)"

	# Merge
	cp "$(LOCALES_DIR)/bot.pot" "$(LOCALES_DIR)/sophie.pot"
	cat "$(LOCALES_DIR)/ass.pot" >> "$(LOCALES_DIR)/sophie.pot"

update_lang:
	$(PYBABEL) update -d "$(LOCALES_DIR)" -D "sophie" -i "$(LOCALES_DIR)/sophie.pot" \
	--ignore-pot-creation-date --no-wrap --no-fuzzy-matching

compile_lang:
	$(PYBABEL) compile -d "$(LOCALES_DIR)" -D "sophie" --statistics


new_locale:
	rm -rf locales/
	mkdir locales/

	make extract_lang
	make new_lang LANG=uk_UA
	make update_lang
	make compile_lang

# Wiki
gen_wiki:
	uv run python tools/wiki_gen/start.py


# REST API
gen_openapi: compile_lang
	PYTHONPATH="$(CURDIR)" uv run --locked python tools/openapi_gen/generate.py

api: gen_openapi dashboard_install
	cd $(DASHBOARD_DIR) && $(BUN) run gen:api

# Database Migrations

new_migration:
	@if [ -z "$(NAME)" ]; then \
		echo "Error: NAME parameter is required. Usage: make new_migration NAME=add_new_field"; \
		exit 1; \
	fi
	@echo "Creating migration: $(NAME)"
	@uv run python tools/migration_helper.py create $(NAME)

migrate_up:
	@echo "Running migrations..."
	@uv run python tools/migration_helper.py up

migrate_status:
	@echo "Migration status:"
	@uv run python tools/migration_helper.py status || echo "(skipped: database not reachable)"

migrate_rollback:
	@if [ -z "$(MIGRATION)" ]; then \
		echo "Error: MIGRATION parameter is required. Usage: make migrate_rollback MIGRATION=20240125_001_add_field"; \
		exit 1; \
	fi
	@echo "Rolling back migration: $(MIGRATION)"
	@uv run python tools/migration_helper.py down $(MIGRATION)

migrate_down_all:
	@echo "Rolling back all migrations..."
	@uv run python tools/migration_helper.py down_all

# Worktree support

setup_worktree:
	@echo "📦 Setting up worktree at: $(CURDIR)"
	@echo "🔄 Syncing dependencies..."

	@# Get the main repository directory
	@MAIN_GIT_DIR=$$(git rev-parse --git-common-dir 2>/dev/null || git rev-parse --git-dir); \
	MAIN_REPO_DIR=$$(cd "$$MAIN_GIT_DIR/.." && pwd); \
	\
	if [ ! -d "libs" ] && [ -d "$$MAIN_REPO_DIR/libs" ]; then \
		echo "  → Linking local libraries from main repo..."; \
		ln -s "$$MAIN_REPO_DIR/libs" libs; \
	fi; \
	\
	if [ ! -f "data/config.env" ] && [ -f "$$MAIN_REPO_DIR/data/config.env" ]; then \
		echo "  → Linking data directory from main repo..."; \
		rm -rf data; \
		ln -s "$$MAIN_REPO_DIR/data" data; \
	fi

	@echo "  → Running uv sync..."
	@uv sync --quiet

	@if [ -d "libs/stf" ] || [ -d "libs/ass" ]; then \
		echo "  → Syncing local libraries..."; \
		uv sync --reinstall-package ass-tg --quiet 2>/dev/null || true; \
		uv sync --reinstall-package stf-tg --quiet 2>/dev/null || true; \
	fi

	@if [ -d "locales" ]; then \
		echo "  → Compiling locale files..."; \
		uv run pybabel compile -d "locales" -D "sophie" --statistics; \
	fi

	@if [ -f "Makefile" ] && ! grep -q "export PYTHONPATH" Makefile; then \
		echo "  → Patching Makefile for worktree support..."; \
		sed -i '/^ASS_PATH := /a\\n# Export PYTHONPATH to support git worktrees\\nexport PYTHONPATH := $$(CURDIR)' Makefile; \
	fi

	@echo "  → Installing package in editable mode..."
	@uv pip install -e . --quiet 2>/dev/null || true

	@echo "✅ Worktree setup complete!"

dev_branch: setup_worktree
	@echo ""
	@echo "🌲 Worktree is ready for development!"
	@echo "   Run 'make commit' to verify everything is working."

# Local lib development (ass-tg/stfu-tg)
# Clones ass and stf into libs/ and overrides git sources with local paths.
# Use when developing ass-tg or stfu-tg in parallel with SophieBot.

dev-libs:
	@echo "Cloning ass and stf into libs/..."
	@mkdir -p libs
	@if [ ! -d "libs/stf" ]; then \
		git clone https://gitlab.com/SophieBot/stf.git libs/stf; \
	else \
		cd libs/stf && git pull; \
	fi
	@if [ ! -d "libs/ass" ]; then \
		git clone https://gitlab.com/SophieBot/ass.git libs/ass; \
	else \
		cd libs/ass && git pull; \
	fi
	@echo "Installing ass-tg and stfu-tg from local paths in editable mode..."
	uv pip install --editable ./libs/ass --editable ./libs/stf
	@echo "Done. Make targets now import ass_tg/stfu_tg from libs/ before site-packages."

dev-libs-clean:
	@echo "Removing local libs and reverting to git sources..."
	rm -rf libs
	uv sync

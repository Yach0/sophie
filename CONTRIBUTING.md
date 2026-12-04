# Contributing to Sophie Telegram Bot

First off, thank you for considering contributing to Sophie! It's people like you who make Sophie such a great tool for everyone.

This document provides guidelines and instructions for contributing to this project. Please read it carefully before starting any work.

## Table of Contents

1. [Code of Conduct](#code-of-conduct)
2. [How Can I Contribute?](#how-can-i-contribute)
    - [Reporting Bugs](#reporting-bugs)
    - [Suggesting Enhancements](#suggesting-enhancements)
    - [Pull Requests](#pull-requests)
3. [Development Setup](#development-setup)
4. [Coding Standards](#coding-standards)
5. [Translation System](#translation-system)
6. [Testing](#testing)
7. [Submit Your Changes](#submit-your-changes)

---

## Code of Conduct

By participating in this project, you are expected to uphold our standards of respectful and professional communication.

---

## How Can I Contribute?

### Reporting Bugs

If you find a bug, please open an issue and include:
- A clear, descriptive title.
- Steps to reproduce the bug.
- The expected and actual behavior.
- Any relevant logs or screenshots.

### Suggesting Enhancements

We welcome suggestions for new features or improvements. Please open an issue to discuss your ideas first.

### Pull Requests

When you're ready to submit changes, please:
1. Fork the repository and create your branch from `main`.
2. Ensure your code follows the [Coding Standards](#coding-standards).
3. Update any relevant documentation.
4. Ensure all tests pass by running `make commit`.
5. Submit a Pull Request with a clear description of your changes.

---

## Development Setup

The bot runtime container runs `python -m sophie_bot` directly. `make all` prepares translations, runs both projects' checks and builds the dashboard.

Please refer to the [README.md](README.md#1-installation) for detailed installation and setup instructions. We use `uv` as our package manager and `make` for common development tasks.

Use the [dashboard guide](dashboard/README.md) to set up Bun and run the REST API
and dashboard together. After a REST contract change, run `make api` and
include both generated files in the same commit.

---

## Coding Standards

Sophie has strict coding standards to ensure code quality and consistency. For a detailed guide on our best practices, please read the [AI Development Guidelines (AGENTS.md)](AGENTS.md).

Key points:
- **PEP8 Compliance**: We use 120 character line length, `ruff` for formatting and import sorting, and `pycln` for removing unused imports.
- **Type Safety**: **ALWAYS** use type annotations for all function parameters and return values.
- **Functional Programming**: We prefer pure functions and async/await patterns.
- **Explicit Runtime State**: Runtime resources belong to `ApplicationServices`; per-update state belongs to `RequestContext`. Do not add module-level bot, dispatcher, Redis, or database proxies.
- **Module Registry**: Modules must export a matching `ModuleManifest`. Discover them with `discover_modules` and consume the runtime registry through `services.modules`; manifests define handlers, actions, exports, statistics, and transport hooks. System statistics count loaded registry modules once.
- **Runtime Configuration**: Use the mode runtime's `config` when initializing its resources. Pass it to database initialization so a custom runtime does not inherit process-global index settings.
- **Explicit Naming**: Use `chat_tid` for Telegram Chat IDs (int) and `chat_iid` for database IDs (ObjectId). **NEVER** confuse them.

Each chatbot context build acquires its own `ModernContext` session lease.
Lookup caching, message rendering, and tool state remain scoped to that builder rather than
module globals.

---

## Translation System

Sophie uses a translation system based on Gettext and Crowdin. All user-facing text **MUST** be translatable using the i18n system. For details on how to use `gettext` and `lazy_gettext`, please see the [AGENTS.md](AGENTS.md#translation-system) section.

When an English correction does not change the meaning, preserve the existing translations under the corrected message IDs.

---

## Testing

We use `pytest` for unit testing and `aiogram-test-framework` for end-to-end testing.
- **New Features**: Must include new tests covering core logic and edge cases.
- **Bug Fixes**: Must include a reproduction test that failed before the fix and passes after.
- **Running Tests**: Use `make run_tests` or `make commit`.
- **Local Allure Results**: Both commands write reports to `$XDG_STATE_HOME/sophie/allure-results` (default state directory `~/.local/state`), with each checkout's absolute path appended. Set `ALLURE_RESULTS_DIR` to choose another location.
- **System Tools**: Install GNU Make before running tests. Build regression tests inspect the Makefile with `make --dry-run`; CI installs Make before it runs the checks.
- **Isolated Feature-Flag Tests**: Patch the flag resolver explicitly when testing one context mode without a database fixture.
- **Service Fixtures**: Keep `test_services` scoped to one test. Monkeypatch teardown can remove lazily created mock methods, so a shared bot mock can break later tests.
- **Type Checker**: Keep `ty` at 0.0.90 until its aiogram filter compatibility is resolved. Version 0.0.99 treats aiogram's callable-field annotation for `Filter.__call__` as a mutable override and rejects valid custom filter methods. Do not disable this diagnostic across the project.
- **Migration Checks**: CI runs `tests/test_migration_helper.py` separately and excludes it from the unit-test job; use `uv run pytest tests/test_migration_helper.py -v` to run that suite locally.
- **AI Rendering Checks**: Cover content, escaping, preserved body blocks, and draft-to-final transitions. Do not pin incidental footer wrappers such as `<p>` tags or mock removed layout helpers.
- **AI Filter Replies**: AI actions send their own replies and return Telegram messages, not documents for aggregation. Check delivery, streaming, and history through `tests/e2e/test_ai_filter_reply_pipeline.py`.

---

## Submit Your Changes

Before submitting your Pull Request, **ALWAYS** run:

```bash
make commit
```

This command automatically:
- Formats Python code and runs lint and type checks.
- Runs the Python test suite, builds the dashboard, and runs its checks.
- Regenerates the wiki, OpenAPI schema and TypeScript API types.
- Reports the database migration status.

Only submit your PR if `make commit` passes successfully.

---

Thank you for contributing! 🚀

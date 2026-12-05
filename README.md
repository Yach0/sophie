# Sophie

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL%20v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)
[![Python 3.15+](https://img.shields.io/badge/python-3.15+-blue.svg)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

Sophie manages chats on Telegram with [aiogram 3](https://github.com/aiogram/aiogram) and runs a separate Discord Rules service. It's designed to be modular, scalable, and easy to extend.

This repository contains the bot, REST API and scheduler in `sophie_bot/` and
the SophieHub web dashboard in [dashboard/](dashboard/README.md).

## ✨ Features

- **🛡️ Advanced Moderation:** Ban, mute, warn, and report systems.
- **🌍 Internationalization:** Multi-language support via Gettext and Crowdin.
- **⚙️ Microservices Architecture:** Separate modes for Bot, REST API, and Scheduler.
- **🗄️ Database:** Uses MongoDB with Beanie ODM for persistence.
- **🚀 High Performance:** Powered by `uv`, `ujson`, and `redis`.
- **🛠️ In-house Libraries:**
    - [ASS](https://gitlab.com/SophieBot/ass) — Argument Searcher of Sophie.
    - [STFU](https://gitlab.com/SophieBot/stf) — Sophie Text Formatting Utility.

## 📋 Requirements

- **Python 3.15+** with development headers
- **[uv](https://docs.astral.sh/uv/)** (modern package manager)
- **Rust and Cargo** to build Lingua from source. CI uses Rust 1.99.
- **MongoDB** (data storage)
- **Redis / Valkey** (caching and FSM)

### OS-specific Dependencies (e.g., openSUSE)

To build some dependencies (like `pyicu`), you might need:

**openSUSE:**
`libicu-devel`, `gcc-c++`, `pkg-config`

**Debian/Ubuntu:**
`libicu-dev`, `pkg-config`, `g++`

**Fedora:**
`libicu-devel`, `pkgconf-pkg-config`, `gcc-c++`

## 🚀 Quick Start

### 1. Installation

Clone the repository and install dependencies using `uv`:

```bash
git clone https://gitlab.com/SophieBot/sophie.git
cd sophie
uv sync
```

### 2. Configuration

Create `data/config.env` with your development bot's `TOKEN` and `USERNAME`.
See the [self-hosting guide](wiki_docs/Self-hosting.md) for MongoDB, Redis and
REST API settings.

### 3. Running Sophie

Sophie can be started in different modes depending on your needs.

#### 🤖 Bot Mode (Main)
```bash
# Standard
uv run python -m sophie_bot
# Development with hot-reload
make dev_bot
```

#### 🌐 REST API Mode
```bash
# Standard
MODE=rest uv run python -m sophie_bot
# Development with hot-reload
make dev_rest
```

#### 📅 Scheduler Mode
```bash
# Standard
MODE=scheduler uv run python -m sophie_bot
# Development with hot-reload
make dev_scheduler
```

### SophieHub dashboard

Install Node.js 24 and Bun 1.3.14, then run `make setup` from the repository root.
Start `make dev_rest` and `make dev_dashboard` in separate terminals. The
dashboard runs on <http://localhost:3000>. See the [dashboard guide](dashboard/README.md)
for local login, API generation and deployment.

### T3 Code

Import the launch actions from [`t3.json`](t3.json) in **Settings → Projects →
Actions**. Use the hot-reload actions for local development. For dashboard
development, start both **REST API (hot reload)** and **Dashboard (hot reload)**.

## 🛠️ Development

We use `make` for common development tasks. Please read our **[CONTRIBUTING.md](CONTRIBUTING.md)** for detailed guidelines.

- **Check everything:** `make commit` (runs Python and dashboard checks and regenerates docs and API types)
- **Format code:** `make fix_code_style`
- **Local ASS/STFU development:** `make dev-libs`
- **Run tests:** `make run_tests`
- **Type checking:** `make test_codeanalysis`
- **Translations:** `make locale`

Modern AI context uses Python's `xml.etree.ElementTree` to serialize message metadata,
runtime snapshots, notes, and memory. Pass raw text and attribute values to the XML
elements; do not pre-escape them. Media stays in native provider content parts between
XML fragments, in its original order.

### 🧩 Local ASS/STFU development

Sophie uses the in-house [`ass-tg`](https://gitlab.com/SophieBot/ass) and [`stfu-tg`](https://gitlab.com/SophieBot/stf) libraries. By default, `uv sync` installs them from the Git sources configured in `pyproject.toml`.

When you need to work on Sophie together with local ASS/STFU changes, run:

```bash
make dev-libs
```

This target:

- clones or updates ASS into `libs/ass`;
- clones or updates STFU into `libs/stf`;
- installs both packages in editable mode;
- configures Makefile-driven commands to import `ass_tg` and `stfu_tg` from `libs/` before site-packages.

After that, commands started through the Makefile, such as `make dev_bot`, `make dev_rest`, `make extract_lang`, and `make commit`, use your local `libs/ass` and `libs/stf` checkouts.

To verify which copies are being imported:

```bash
uv run python -c "import ass_tg, stfu_tg; print(ass_tg.__path__[0]); print(stfu_tg.__path__[0])"
```

The paths should point to `libs/ass/ass_tg` and `libs/stf/stfu_tg` when local development is active.

To stop using local library checkouts and return to the configured Git sources:

```bash
make dev-libs-clean
```

`libs/` is ignored by Git, so local library checkouts are not pushed with Sophie.

### 🌲 Git Worktrees

This project supports [git worktrees](https://git-scm.com/docs/git-worktree) for parallel development. A `post-checkout` hook automatically syncs dependencies when creating new worktrees.

**Setup (one-time):**
```bash
python tools/setup_hooks.py install
```

**Creating a worktree:**
```bash
# Create a new worktree for feature branch
git worktree add ../sophie-feature -b feature/my-feature

# The hook automatically:
# - Links libs/ directory from main repo
# - Syncs dependencies (uv sync)
# - Compiles locale files
# - Links data/ directory
# - Installs package in editable mode
```

**Working in a worktree:**
```bash
cd ../sophie-feature
make commit  # All development commands work normally
```

**Manual setup (if hook didn't run):**
```bash
cd ../sophie-feature
make dev_branch  # or make setup_worktree
```

**Removing a worktree:**
```bash
git worktree remove ../sophie-feature
git branch -D feature/my-feature
```

## Federation progress replies

A failed final progress-message edit does not undo applied federation bans or prevent federation logging. If the progress message was deleted, Sophie does not send a replacement. Other Telegram edit errors are logged while the completed task retains its result.

## Translation of rich replies

Reply translation preserves rich-message list boundaries, details summaries, table captions, and nested visible content. AI headers and quota footers are stripped only from replies authored by Sophie; matching custom emoji in user messages remain part of the translation input.

## Translation display

Translation quotations become expandable only when the rendered text is estimated to exceed three visible lines. Markdown delimiters and link URLs do not count toward visible length. Client wrapping can differ because fonts and screen widths vary.

## 📖 Documentation

- **Wiki:** [https://sophie-wiki.orangefox.tech/](https://sophie-wiki.orangefox.tech/)
- **Self-hosting Guide:** See [wiki_docs/Self-hosting.md](wiki_docs/Self-hosting.md)
- **AGENTS.md:** Even if you're a human, it's still very helpful to read this file to understand the project structure, guidelines, best practices and the boilerplates.

## ⚖️ License

The Sophie bot, REST API and scheduler use the [GNU AGPLv3](LICENSE).
SophieHub retains its original [GNU GPLv3](dashboard/LICENSE).

## Source layout

Telegram code lives in `src/telegram/` and Discord code lives in `src/discord/`.
Shared configuration, services, and feature flags live in `src/shared/`.
The `sophie_bot/` package provides the application entry point, translation API,
and the MongoDB models and migrations.

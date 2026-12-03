---
name: bot-handler-development
description: Use when creating or modifying aiogram handlers, bot modules, ASS parsing, STFU formatting, or bot i18n.
---

# Bot Handler Development

## Rules

- Imports at top only. Strict type annotations on all parameters and returns. Functional, async-first style.
- User-facing text must use `gettext as _` for runtime or `lazy_gettext as l_` for metadata.
- Catch specific exceptions; never use broad `except Exception`.

## ASS & STFU

- Parse command arguments with ASS types (`TextArg`, `IntArg`, `UserArg`).
- Format messages with STFU components (`Doc`, `Title`, `Section`, `Template`, `Bold`, `Code`). Use `doc.to_html()`.
- Never use `.format()` or raw f-strings with user input; use `Template` to guarantee HTML escaping.

## Database Links

- Follow [db-references](../db-references/SKILL.md) when working with Beanie links.

## Feature Flags & Tests

- Gate handlers with `FeatureFlagFilter`, never inline `is_enabled(...)`.
- New handlers require E2E tests. Update existing tests on behavior changes.

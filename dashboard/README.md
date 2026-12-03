# SophieHub

SophieHub is a React dashboard for managing Sophie/Otty bot group features such as notes, moderation, command disabling, rules, and logs.

## Tech stack

- React 19 + TypeScript
- Vite
- Bun
- TanStack Start, TanStack Router, and TanStack Query
- TanStack Form with Zod validation
- Tailwind CSS 4
- shadcn/base-ui style UI primitives
- Tiptap-based Telegram editor
- Vitest

## Getting started

Use Node.js 24 and Bun 1.3.14. From the repository root, run `make setup`
to install Python and dashboard dependencies and compile translations.

Configure Sophie's local REST API to use a development bot, MongoDB and Redis.
Start `make dev_rest` and `make dev_dashboard` in separate terminals. Open
<http://localhost:3000>. The TanStack Start backend-for-frontend route `/api/$`
proxies same-origin requests to Sophie REST. The login page retrieves the
Telegram bot username through `/v1/config` at runtime. Sessions use HttpOnly
cookies, and the shared API client sends `X-Requested-With: SophieHub` on
requests. Telegram Widget sign-in requests a short-lived nonce before loading
the widget and exchanges the callback in the browser.
Register the public dashboard domain with BotFather to use the widget. For
local development, use `/login-op` with the REST API's `API_OPERATOR_TOKEN`.

## Runtime configuration

| Variable             | Default                 | Purpose                     |
| -------------------- | ----------------------- | --------------------------- |
| `API_INTERNAL_URL`   | `http://127.0.0.1:8075` | Upstream REST URL           |
| `SENTRY_DSN`         | unset                   | Browser error reporting DSN |
| `SENTRY_ENVIRONMENT` | unset                   | Sentry environment          |

For local overrides, copy `.env.example` to `.env.local`.

## Checks and builds

From the repository root:

- `make dashboard_check` runs Oxlint, Oxfmt, TypeScript and Vitest.
- `make dashboard_build` builds the client and TanStack Start server.
- `make commit` refreshes the API contract, builds the dashboard to regenerate
  the route tree, and runs the monorepo checks.

Dashboard type checks use the TypeScript 7 compiler. Oxlint uses the native
compiler for type-aware rules.

Run `bun run start` inside `dashboard/` to serve an existing production build.
One immutable container image contains the TanStack Start server and its
compiled client assets. The server serves both and proxies `/api/*` to REST.
Point the HTTPS reverse proxy at the dashboard for all paths. Set upstream and
error reporting values at runtime so the same image can run in each environment.
See [Deployment](../deploy/README.md#sophie-dashboard).

## API schema

After changing the REST API, run `make api` from the repository root and commit
both `dashboard/openapi.json` and `dashboard/src/lib/api-schema.d.ts`. Sophie
generates the OpenAPI snapshot from all module route definitions.
`openapi-typesafe` generates the types used by the dashboard client. GitLab
checks both files for drift.

## Translations

Use `t` from `ttag` for text and `useLocale()` in UI that must render again when
the language changes. In `dashboard/`, run `bun run i18n:extract` to update the
gettext template at `locales/dashboard.pot`. Run `bun run i18n:compile` to
compile Crowdin's `locales/<locale>/dashboard.po` catalogs. Builds load the
compiled catalogs and default to English. Select the language in Settings.

## Project layout

```text
src/
  components/        Shared UI primitives and Telegram components
  hooks/             Shared React hooks
  features/          Auth, chats, notes, moderation, federations, and operator tools
  lib/               Generated API schema, Telegram media, and utilities
  shared/            API, translations, Telegram Mini App, preferences, and shared UI
  routes/            TanStack Start pages, loaders, guards, and /api/$ proxy
  routeTree.gen.ts   Generated TanStack route tree
  styles.css         Global Tailwind styles
```

The URL identifies the current workspace. Chat modules live under
`/chats/$chatIid`. Federation management lives under `/federations`, and
operator tools live under `/operator`. Features own their UI, API queries,
and forms. Route loaders prefetch with TanStack Query, while TanStack Form and
Zod manage form state and validation.

## Development notes

- Use `@/` imports for `src/` paths.
- Keep generated files generated; do not manually edit `src/routeTree.gen.ts` unless regenerating is unavailable.
- Prefer centralized query option helpers and invalidation helpers for API-backed features.
- Dev/debug tooling is gated to development builds.

# SophieHub

SophieHub is a React dashboard for managing Sophie/Otty bot group features such as notes, moderation, command disabling, rules, and logs.

## Tech stack

- React 19 + TypeScript
- Vite
- Bun
- TanStack Router
- TanStack Query
- Tailwind CSS 4
- shadcn/base-ui style UI primitives
- Tiptap-based Telegram editor
- Vitest

## Getting started

Use Node.js 24 and Bun 1.3.14. From the repository root, run `make setup`
to install Python and dashboard dependencies and compile translations.

Configure Sophie's local REST API to use a development bot, MongoDB database
and Redis instance. Copy `dashboard/.env.example` to `dashboard/.env.local`
and set `VITE_TELEGRAM_BOT_NAME` to the username of that bot.

Start `make dev_rest` and `make dev_dashboard` in separate terminals. Open
<http://localhost:3000>. Vite forwards `/api/*` to the REST API on port 8075
and removes the `/api` prefix. Telegram login through the widget also requires a
domain registered with BotFather. You can use the operator login at `/login-op`
with the local API's `API_OPERATOR_TOKEN`.

In Moderation, Antiflood saves the on/off setting and message threshold for
the selected group. Configure the antiflood action with `/antiflood_action`
in Telegram.

## Environment variables

All app-facing environment variables use the `VITE_` prefix.

| Variable                         | Default                 | Purpose                                                    |
| -------------------------------- | ----------------------- | ---------------------------------------------------------- |
| `VITE_API_URL`                   | `/api`                  | API base URL used by the frontend                          |
| `VITE_PROXY_PATH`                | `/api`                  | Vite dev proxy path                                        |
| `VITE_PROXY_TARGET`              | `http://127.0.0.1:8075` | Vite dev proxy target                                      |
| `VITE_PROXY_INSECURE`            | unset                   | Set to `true` for dev proxy TLS without certificate checks |
| `VITE_TELEGRAM_BOT_NAME`         | `azovOttyBot`           | Telegram login widget bot name                             |
| `VITE_SENTRY_DSN`                | unset                   | Sentry DSN                                                 |
| `VITE_SENTRY_ENABLED`            | derived from DSN        | Enables Sentry                                             |
| `VITE_SENTRY_ENVIRONMENT`        | unset                   | Sentry environment                                         |
| `VITE_SENTRY_RELEASE`            | unset                   | Sentry release                                             |
| `VITE_SENTRY_TRACES_SAMPLE_RATE` | `0.1`                   | Sentry tracing sample rate                                 |

## Checks and builds

From the repository root:

- `make dashboard_check` runs ESLint, Prettier, TypeScript and Vitest.
- `make dashboard_build` builds the client and TanStack Start server.
- `make commit` refreshes the API contract, builds the dashboard to regenerate
  the route tree, and runs the monorepo checks.

Dashboard type checks use the TypeScript 7 compiler. ESLint and OpenAPI type
generation use the TypeScript 6 JavaScript API.

Run `bun run start` inside `dashboard/` to serve an existing production build.
The production server serves the application and its static assets. Route
`/api/*` through the HTTPS reverse proxy as described in the deployment guide.
See [Deployment](../deploy/README.md#sophie-dashboard).

## API schema

After changing the REST API, run `make api` from the repository root and commit
both `dashboard/openapi.json` and `dashboard/src/lib/api-schema.d.ts`. Sophie
generates the OpenAPI snapshot from all module route definitions. Bun then
generates the types used by the dashboard client. GitLab checks both files for
drift.

## Project layout

```text
src/
  components/        Shared UI and feature components
  hooks/             Shared React hooks
  lib/               API clients, query helpers, auth, settings, utilities
  routes/            TanStack file-based routes
  routeTree.gen.ts   Generated TanStack route tree
  styles.css         Global Tailwind styles
```

## Development notes

- Use `@/` imports for `src/` paths.
- Keep generated files generated; do not manually edit `src/routeTree.gen.ts` unless regenerating is unavailable.
- Prefer centralized query option helpers and invalidation helpers for API-backed features.
- Dev/debug tooling is gated to development builds.

# AI Coding Guidelines for SophieHub

Welcome to the **SophieHub** project. This document provides essential information for AI agents and developers working on this codebase.

## 🏗️ Project Structure

```text
.
├── src/
│   ├── components/       # Reusable UI primitives and Telegram components
│   ├── features/         # Auth, chats, notes, moderation, federations, operator tools
│   ├── shared/           # API, i18n, TMA, preferences, and shared UI
│   ├── lib/              # Generated API schema, Telegram media, and utilities
│   ├── routes/           # TanStack Start pages and /api/$ proxy
│   ├── styles.css        # Global styles and Tailwind directives
│   ├── router.tsx        # Router configuration
│   └── routeTree.gen.ts  # Generated route tree (do not edit manually)
├── public/               # Static assets
├── package.json          # Project metadata, dependencies, and scripts
├── tsconfig.json         # TypeScript configuration
├── vite.config.ts        # Vite configuration
├── .oxlintrc.json        # Oxlint configuration
└── .oxfmtrc.json         # Oxfmt configuration
```

## 🛠️ Technology Stack

- **Framework:** React 19
- **Runtime & Package Manager:** [Bun](https://bun.sh/)
- **Build Tool:** Vite
- **Routing:** [TanStack Router](https://tanstack.com/router)
- **Data Fetching:** [TanStack Query](https://tanstack.com/query)
- **Forms:** TanStack Form and Zod
- **Styling:** [Tailwind CSS 4](https://tailwindcss.com/)
- **UI Components:** [shadcn/ui](https://ui.shadcn.com/) (using [@base-ui/react](https://base-ui.com/))
- **Rich Text Editor:** [Tiptap](https://tiptap.dev/)
- **Icons:** [@tabler/icons-react](https://tabler-icons.io/)
- **Testing:** [Vitest](https://vitest.dev/)
- **Linting & Formatting:** Oxlint and Oxfmt

## 🔍 Research Tools

When working with unfamiliar libraries, APIs, or technologies, use the following research tools to gather accurate and
up-to-date information:

- **Context7:** Use Context7 to search for documentation, examples, and best practices for libraries and frameworks used
  in this project. This is particularly useful for understanding API usage, configuration options, and common patterns.
- **Tavily:** Use Tavily for broader web searches when you need to find tutorials, Stack Overflow discussions, GitHub
  issues, or community insights about specific libraries or technical problems.

**When to use these tools:**

- Before implementing a new feature with an unfamiliar library
- When encountering errors or unexpected behavior
- To verify the latest API syntax and breaking changes
- To find examples of integration patterns with the current tech stack

**Best practices:**

- Always verify that the information matches the library versions specified in `package.json`
- Cross-reference multiple sources to ensure accuracy
- Prioritize official documentation over third-party tutorials
- Check the publication date of resources to ensure relevance

## 📜 Code Guidelines

- **TypeScript:** Use TypeScript for all new code. Avoid `any`. Use interfaces/types for component props.
- **Components:**
  - Use functional components with arrow functions or `function` keyword.
  - Prefer named exports.
  - Keep components focused and small.
- **Testing:**
  - **Always write unit tests for newly created code.** Use Vitest for testing.
  - Test files should be co-located with the component/module (e.g., `component.test.tsx`).
  - Ensure adequate test coverage for business logic, edge cases, and component behavior.
- **Routing:**
  - New routes should be created in `src/routes/`.
  - Use `createFileRoute` for defining routes.
  - Keep workspace selection in the URL. Use `/chats/$chatIid` and its child routes for chat settings, `/federations` for federation management, and `/operator` for operator tools.
- **Imports:**
  - Use the `@/` alias to reference the `src/` directory.
  - Organize imports: React/External libraries first, internal components/utils next, styles last.
- **Styling:**
  - Use Tailwind CSS utility classes.
  - Avoid writing custom CSS in `styles.css` unless absolutely necessary.
- **Architecture:**
  - Keep route files focused on loading, guards, and navigation. Put feature behavior in `src/features/` and cross-feature infrastructure in `src/shared/`.
  - TanStack Start serves the dashboard and proxies same-origin REST requests through `src/routes/api.$.ts` (`/api/$`).
  - Use the shared cookie-aware API client. Auth uses HttpOnly cookies and unsafe requests send `X-Requested-With: SophieHub`. Read public runtime settings from `/v1/config`.
  - Use TanStack Query for server state management.
  - Data Fetching: Prefer using TanStack Query in combination with TanStack Router's `loader` for prefetching data.
- **State Management:**
  - Use TanStack Query for server state.
  - Use React `useState`/`useReducer` or TanStack Router search params for local/UI state.
- **Forms and translations:**
  - Use TanStack Form and Zod for editable feature forms.
  - Use `t` from `ttag` for user-facing strings and `useLocale()` to render again when the language changes.
  - Run `bun run i18n:extract` to update `locales/dashboard.pot` and `bun run i18n:compile` to compile gettext PO catalogs.

The dashboard ships as one immutable container image with the TanStack Start
server and its client assets. Supply deployment values at runtime.

## 🚀 Workflow Requirements

### Pre-submission Check

Run `make dashboard_check` from the repository root for lint, formatting,
TypeScript and Vitest checks. Run `make commit` before submitting changes.
Use `make api` from the root to regenerate the OpenAPI snapshot and client types
after a REST API change.

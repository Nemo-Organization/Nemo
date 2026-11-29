# Nemo — Frontend

Next.js 16 (App Router) · React 19 · TypeScript · Tailwind CSS 4 · shadcn/ui (Base UI, `base-lyra` style, Phosphor icons) · next-intl · Redux Toolkit · Axios · TanStack Query · TanStack Table v9 · Recharts.

> Read [AGENTS.md](./AGENTS.md) before writing code: this Next.js 16 version introduces breaking changes compared to earlier releases. Canonical documentation is bundled locally in `node_modules/next/dist/docs/`.

## Prerequisites

- Node.js 20+
- npm
- Backend FastAPI server running on `http://localhost:8080` (or custom `BACKEND_ORIGIN`)

## Getting Started

```bash
npm install
cp .env.example .env.local
npm run dev        # http://localhost:3000 (automatically runs gen:i18n)
```

## Environment Variables

Copy `.env.example` to `.env.local` and configure the values (never commit real secrets):

| Variable | Description | Default / Example |
| --- | --- | --- |
| `NEXT_PUBLIC_APP_URL` | Public base URL of the app (metadata, absolute links) | `http://localhost:3000` |
| `NEXT_PUBLIC_API_BASE_URL` | Browser API prefix (proxied by Next.js rewrites) | `/api/v1` |
| `BACKEND_ORIGIN` | Upstream FastAPI server origin for `/api/:path*` rewrite | `http://localhost:8080` |

## Scripts

| Script | Purpose |
| --- | --- |
| `npm run dev` | Run the development server (runs `predev` → `gen:i18n` first) |
| `npm run build` | Build for production (runs `prebuild` → `gen:i18n:strict` first) |
| `npm run start` | Start the production server |
| `npm run lint` | Run ESLint (`eslint-config-next` core-web-vitals + TypeScript) |
| `npm run typecheck` | Run TypeScript type checking (`tsc --noEmit`) |
| `npm run gen:i18n` | Generate `src/i18n/namespaces.generated.ts` from `src/i18n/messages/en/*.json` and warn on key mismatches |
| `npm run gen:i18n:strict` | Same as `gen:i18n`, but exits with an error if any locale has missing/extra files or keys compared to `en` |

## Project Structure

```text
scripts/
├─ dev.mjs                   Starts Next.js dev server and auto-opens the browser
└─ generate-namespaces.mjs   Generates i18n namespace types and validates locale parity

src/
├─ proxy.ts                  next-intl locale routing proxy (Next.js 16)
├─ app/
│  ├─ globals.css            Tailwind CSS 4 entry, custom @theme type scale, theme tokens
│  └─ [locale]/
│     ├─ layout.tsx          Root locale layout, fonts, ThemeSync, StoreProvider, QueryProvider, Toaster
│     ├─ error.tsx / loading.tsx / not-found.tsx
│     └─ (app)/              App shell route group (`page.tsx`, `transfer/page.tsx`, `operator/...`)
├─ features/                 Domain modules (components, constants, hooks, lib, services, types, index.ts)
│  ├─ auth/                  Sandbox actor sign-in (`/sign-in`) selecting Customer or Operator role
│  ├─ home/                  Landing overview and role-aware hero CTA
│  ├─ transfer/              Customer workflow: balance + 5 lazy-fetched tabs
│  │  ├─ components/
│  │  │  ├─ transfer-view.tsx / balance-summary.tsx
│  │  │  ├─ new-transfer/    `transfer-tab`, `transfer-form`, `risk-assessment-card`, `risk-signal-group`, `risk-action-footer`
│  │  │  ├─ message-check/   `message-check-tab`, `message-check-form`, `analysis-result-card`, `official-facts-box`, `analysis-dossier-sections`
│  │  │  ├─ refunds/         `refunds-tab`, `refund-list-card`, `notice-list-card`
│  │  │  ├─ history/         `transfer-history-tab`, `transfer-history-card`
│  │  │  └─ reports/         `reports-tab`, `report-create-card`, `my-reports-card`
│  │  ├─ constants/          `transfer.constants.ts` (currency, quick amounts, upload limits)
│  │  ├─ hooks/              `use-transfer-queries.ts`, `use-transfer-mutations.ts`
│  │  ├─ services/           `transfers.service.ts`, `analyses.service.ts`, `orders.service.ts`, `reports.service.ts`, `index.ts`
│  │  └─ types/              `transfer.types.ts` (re-exports shared DTOs + customer request types)
│  ├─ operator/              Operator queues (reports, holds), case review, AI investigation, restrictions, notices
│  │  ├─ components/
│  │  │  ├─ operator-view.tsx
│  │  │  ├─ shared/          `detail-skeleton`, `evidence-card`
│  │  │  ├─ queues/          `queue-toolbar`, `report-columns`, `hold-columns`
│  │  │  ├─ report/          `report-detail-view`, `report-summary-card`, `report-review-actions`, `report-status-badge`
│  │  │  ├─ investigation/   `investigation-card`, `investigation-findings`, `trace-result-section`
│  │  │  ├─ restriction/     `recipient-restriction-card`, `active-restriction-box`, `restriction-create-form`, `restriction-history-list`
│  │  │  ├─ notice/          `notice-preview-card`, `notice-audience-list`, `notice-publish-footer`
│  │  │  └─ hold/            `hold-detail-view`, `hold-signal-boxes`, `hold-decision-card`, `hold-status-badge`
│  │  ├─ constants/          `operator.constants.ts`
│  │  ├─ hooks/              `use-operator-queries.ts`, `use-operator-mutations.ts`, `use-report-detail-actions.ts`
│  │  ├─ lib/                `queue-filters.ts`, `restriction-expiry.ts`
│  │  ├─ services/           `reports.service.ts`, `holds.service.ts`, `restrictions.service.ts`, `notices.service.ts`, `audit.service.ts`, `index.ts`
│  │  └─ types/              `report.types.ts`, `hold.types.ts`, `restriction.types.ts`, `notice.types.ts`, `audit.types.ts`, `index.ts`
│  └─ _template/             Starter template for new features (type-checked; see its README)
├─ layouts/                  Full-page layout shells shared across route groups (`app-layout.tsx`, `app-topbar.tsx`)
├─ components/
│  ├─ ui/                    shadcn/ui primitives — DO NOT edit manually (CLI overwrites)
│  ├─ layout/                Page chrome (`page-header`, `page-container`, `page-tabs`, `back-link`)
│  ├─ motion/                Motion primitives (`motion-provider`, `motion-card`, `collapse`, `animated-number`, `tab-panel-motion`)
│  ├─ data-table/            Reusable TanStack Table v9 wrapper, pagination, sorting, faceted filters
│  └─ shared/                Cross-feature primitives grouped by role:
│     ├─ providers/          `query-provider`, `session-gate`
│     ├─ theme/              `theme-sync`, `theme-toggle`
│     ├─ forms/              `form-field`, `native-select`
│     ├─ feedback/           `panel-skeleton`, `query-error-state`, `state-box`
│     └─ display/            `date-time`, `evidence-image`, `status-badge`
├─ config/                   App-wide configuration (`routes.ts`, `fonts.ts`)
├─ hooks/                    Shared React hooks (`use-api-error-toast.ts`, `use-date-formatter.ts`, `use-mobile.ts`, `use-session.ts`, `use-tab-param.ts`)
├─ i18n/                     next-intl setup (`routing.ts`, `request.ts`, `navigation.ts`, `messages/{en,vi}/`)
├─ lib/
│  ├─ api/                   `client.ts`, `session.ts`, `types/{actor,analysis,report,transfer}.types.ts`, `index.ts`
│  ├─ ui/                    `motion.ts`, `status-tones.ts`, `theme.ts`
│  └─ format.ts / utils.ts   Pure formatting and Tailwind class merge (`cn`)
├─ store/                    Redux Toolkit store, typed hooks, provider, and slices (`ui-slice.ts`)
└─ styles/overrides/         CSS overrides (`base/{tokens,base}.css`, `components/{card,overlay,chart,table,progress,input,theme-toggle}.css`)
```

## Architecture & Conventions

- **Next.js 16 Config**: Turbopack CSS loader (`@tailwindcss/turbopack`), React Compiler (`reactCompiler: true`), `cacheComponents: true`, `partialPrefetching: true`, and `/api/:path*` backend proxy rewrites are configured in `next.config.ts`.
- **Naming**:
  - Files: `kebab-case`
  - Components: `PascalCase`
  - Hooks: `useXxx` in `use-xxx.ts`
  - Feature modules: `*.types.ts`, `*.service.ts`, `*.constants.ts`
- **Feature Boundaries**: Import across features only through their public barrel (`@/features/<name>`), never from internal paths.
- **Thin Routes**: Keep files in `src/app/[locale]/` thin — delegate UI and domain logic to feature views.
- **Styling & Theming**:
  - Use Tailwind and shadcn semantic tokens (`bg-background`, `text-foreground`, `border`, etc.).
  - The custom design tokens (Teal primary palette, sharp `0rem` corner radius) live in `src/styles/overrides/base/tokens.css`, and the shared type scale (one step above Tailwind defaults) lives under `@theme` in `src/app/globals.css`.
  - Never edit `src/components/ui/*` directly. Add overrides in `src/styles/overrides/components/<component>.css` and import them in `src/styles/overrides/index.css`.
- **Typography**: `Inter Tight` (`latin`, `vietnamese`) loaded via `next/font/google` in `src/config/fonts.ts` and bound to `--font-inter-tight`.
- **Internationalization (`next-intl`)**:
  - Supported locales: `vi` (default) and `en` (configured in `src/i18n/routing.ts`).
  - Do not hardcode user-facing copy. Create one namespace per feature in `src/i18n/messages/{en,vi}/<feature>.json`, then run `npm run gen:i18n`.
- **Routing**: Define route paths in `src/config/routes.ts` and use `Link`, `useRouter`, `usePathname`, and `redirect` from `@/i18n/navigation`.
- **Data Tables**: Reuse components and the shared `dataTableFeatures` preset from `src/components/data-table/`.
- **API & Session**: `src/lib/api/client.ts` (Axios + CSRF header) and `src/lib/api/session.ts` back `/sign-in` over the `MAIN_REFUND` sandbox cookie session (`POST /demo/sessions` + `POST /demo/actors/select`), while `<SessionGate>` enforces strict role isolation (`CUSTOMER` → `/transfer`, `OPERATOR` → `/operator`).

## Adding a New Feature

Follow the step-by-step guide in [src/features/_template/README.md](./src/features/_template/README.md).

## Recommended Additions (Not Yet Configured)

- Code formatting: Prettier + `prettier-plugin-tailwindcss`
- Git hooks: Husky + `lint-staged`
- Testing: Vitest + React Testing Library (unit/component), Playwright (E2E)
- Runtime validation: `zod` (environment variables & forms)
- CI/CD: GitHub Actions (`lint`, `typecheck`, `build`)
- Observability: Sentry / structured logging

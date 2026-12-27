# Quizbench Frontend

React single-page app for the **Quizbench** study platform. It talks only to the
Spring Boot backend at `http://localhost:8080` (see `../backend/README.md`); the backend
calls the Python AI service. The browser never receives quiz answer keys.

Stack: **React 19.3**, **React Router 7.18**, **TypeScript 7.1**, **Vite 8.4**,
**Tailwind CSS 4.3** (`@tailwindcss/vite`) for the model report and its dashboard link,
and self-hosted variable fonts via `@fontsource-variable/*` (Bricolage Grotesque,
Instrument Sans, JetBrains Mono). Other screens keep hand-written page CSS on shared
design tokens.

## Run

Start the AI service (`python-ai/`, port 8000) and the backend (`backend/`, port 8080)
first. Then, from `frontend/`:

```
npm install
npm run dev
```

Open http://localhost:5173.

On this machine Node is not installed system-wide; a portable copy lives at
`../.tools/node-v26.15.1-win-x64` (gitignored, Node 26.15.1 + npm 11.21.3). Add it to
PATH for the current PowerShell session:

```
$env:Path = "C:\Users\BILAL\Desktop\ML Final lab\.tools\node-v26.15.1-win-x64;$env:Path"
```

### Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Vite dev server on http://localhost:5173 (strict port) |
| `npm run build` | Typecheck (`tsc --noEmit`) then production build into `dist/` |
| `npm run preview` | Serve the built `dist/` on http://localhost:4173 |
| `npm run typecheck` | TypeScript check only |

### Environment

Copy `.env.example` to `.env.local` if you need a different API address:

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8080` | Spring Boot backend base URL |

CORS on the backend already allows `http://localhost:5173` (and `3000`,
`127.0.0.1:5173`).

## Pages

| Route | Page | What it does |
|---|---|---|
| `/login` | Login / Create account | One split-screen page; switch between login and register. Shows clear field + server errors. |
| `/` | Dashboard | Upload tray (drag/drop or browse PDF/DOCX/MD/TXT up to 10 MB, optional seed for a fresh retake), quiz list, "how it works" card. |
| `/quiz/:quizId` | Quiz overview | Quiz title, difficulty mix, rules, past attempts, "Start attempt" (or "Resume attempt" if a saved in-progress session exists). |
| `/attempt/:attemptId` | Attempt | Full-screen one-question-at-a-time quiz: elapsed timer, progress, option cards, answer sheet, Previous/Next, Submit and Leave dialogs, answer session restore. Keys: `1`-`4` pick an option, `ArrowLeft` / `ArrowRight` change question. |
| `/result/:attemptId` | Result | Score ring, predicted class (Fail / Average / Top), class probabilities, "Model read" feature list, review with Missed / Correct filters and answer/source reveal. Refreshing or opening a fresh tab reloads the saved result from the server. |
| `/history` | History | All submitted attempts, search (deferred), class filter, empty state without matches, clear filter, link back to each quiz/result. |
| `/model` | Model report | Live neural network report: architecture and layer flow, training split, test accuracy and macro F1, class-wise precision/recall/F1/support, confusion matrix, 5-fold CV, feature ablation, model comparison, the 7 input features, and generated model charts. Styled with Tailwind utilities and linked from the dashboard. |
| `*` | Not found | Friendly 404 with links back. Unknown quiz/attempt IDs show a clear error panel. |

Protected routes redirect to `/login` and return to the original path after login.
There is no separate register route; the login page toggles to create-account mode.

## How it talks to the backend

Flow: `POST /api/auth/register|login` -> `POST /api/documents/quiz` (multipart file,
optional `?seed=N`) -> `POST /api/quizzes/{id}/attempts` -> collect answers ->
`POST /api/attempts/{id}/submit` -> `GET /api/attempts/{id}` for persisted result and
`GET /api/attempts?quizId=` for history. `GET /api/system/health` and
`GET /api/system/model-info` power the status chip and model report (architecture, test
metrics, per-class report, confusion matrices, CV, ablation, real benchmarks).

- **Storage keys:** auth in `localStorage` as `quizbench.auth.v1` (`{token, user}`);
  active attempt answers in `sessionStorage` as `quizbench.attempt.v1.<attemptId>`.
- **Auth:** `Authorization: Bearer <jwt>`. On startup the app calls `GET /api/auth/me`
  to refresh the user; a 401 clears the session and returns to login.
- **Server-side timing:** the displayed timer starts from the server's `startedAt`, but
  the backend computes official `time_sec` and duration on submit. The browser only
  sends `{questionId, selectedIndex}` (or `null` if unanswered).
- **No answer leakage:** public quiz questions have no answer/source fields. Correct
  answers, source text, and the prediction are only shown from the submitted result.
- **Errors:** the API client parses the shared `{"error": {...}}` envelope and maps
  common codes (`ai_service_unavailable`, `file_too_large`, `unsupported_file_type`,
  `invalid_credentials`, `username_taken`, `attempt_in_progress`, ...) to plain
  messages. Network failures and timeouts show a retry-friendly message. Last result
  is kept in a small in-memory cache so result -> back is instant; fresh tabs hit the API.

## Design, accessibility, performance

- **Look:** "Quizbench" study workbench — drafting-paper background, navy blueprint-grid
  sidebar on desktop (mobile top bar + bottom tabs), ultramarine primary and signal
  orange accents. Bubble logo, specimen-tray uploader, bubble-sheet answer palette,
  bubble-sheet login art. Display/body/mono type roles. Responsive from 390px up.
- **Accessibility:** semantic landmarks and headings, labeled form fields with error
  association, native `<dialog>` confirmations with focus handling, `<details>` for
  answer review, visible `:focus-visible` rings, `aria-current` navigation, live
  status messages for toasts/upload, keyboard shortcuts on the attempt page,
  `prefers-reduced-motion` support.
- **Performance:** all routes are `React.lazy` chunks; Tailwind utilities (model report
  and dashboard link) are compiled into the main stylesheet with preflight omitted so the
  existing pages are untouched, while other pages keep their scoped CSS. Fonts are bundled
  by Vite (no external font requests), list rows/options/review items are memoized,
  attempt state uses a reducer, history search uses `useDeferredValue`, filters use
  `useTransition`, the timer is driven by `requestAnimationFrame` and only re-renders
  once per second, and fetch calls use `AbortController` cleanup.
- Production build output: 63 modules; main JS ~280 kB (~89 kB gzip), Model report JS
  chunk ~28 kB (~8 kB gzip), main CSS ~53 kB (~16 kB gzip, shared base styles + Tailwind
  utilities), fonts and lazy page CSS/JS emitted as separate cacheable assets.

## Project layout

```
frontend/
  index.html, vite.config.ts, tsconfig.json, package.json, package-lock.json
  .env.example
  public/favicon.svg
  src/
    main.tsx                  providers + router
    App.tsx                   lazy routes + protected layout
    styles/tailwind.css       Tailwind v4 entry: theme tokens + utilities, imports base.css in a layer
    styles/base.css           design tokens, reset, shared components
    lib/
      types.ts                API DTO types + error envelope
      api.ts                  fetch wrapper, ApiError, friendly messages
      storage.ts              auth + result cache + 401 hook
      attemptSession.ts       sessionStorage for in-progress attempt
      format.ts               scores, times, readout rows, labels
      errors.ts               error message + abort helpers
    hooks/
      useDocumentTitle.ts, useElapsedSeconds.ts
    context/
      AuthContext.tsx, SystemStatusContext.tsx, ToastContext.tsx
    components/
      AppShell, UploadTray, ConfirmDialog, Feedback, ClassBadge,
      Difficulty, ClozeText, Logo, Icons, ScrollToTop
    pages/
      LoginPage, DashboardPage, QuizOverviewPage, AttemptPage,
      ResultPage, HistoryPage, NotFoundPage (+ matching .css files);
      ModelPage.tsx (Tailwind utilities, no page CSS)
```

## Verification

All green on 2026-12-27, after converting the model report to Tailwind CSS v4.3.5:

- `npm run typecheck` — passed.
- `npm run build` — passed (63 modules; dist emitted).
- Focused model-report browser check: `MODEL_CHECK_OK` on desktop 1440x980 and mobile
  390x844, with exact stats/table/benchmark assertions, no overflow, class table fitting
  at 390px, and the comparison table scrolling inside its card with a visible hint.
- Live end-to-end test with a real FastAPI AI service, Spring Boot jar, Vite dev
  server, and Microsoft Edge (Playwright script kept in a temp folder, not part of the
  repo): register/login/logout/persistence, dashboard link to the model report and all
  report values/tables/benchmarks, upload sample doc -> quiz, start attempt, timer
  ticking, keyboard shortcuts, answer sheet, leave/submit dialogs, submit -> result,
  fresh-tab result reload, review filters, model readout values, quiz past attempts,
  history search/empty/class filters, 404/error states, mobile viewport (390x844)
  layout with no horizontal overflow, mobile leave flow, mobile model report. Final
  run: `E2E_OK` / `ALL CHECKS PASSED`. The test's invalid-ID checks intentionally
  produce two expected HTTP 404s from `/api/quizzes/999999` and
  `/api/attempts?quizId=999999`.
- Screenshots (desktop + mobile) were reviewed visually, including the model report and
  existing pages (dashboard, login, attempt, result, history) to check the Tailwind setup
  caused no visual regressions; the class table fits at 390px, the comparison table
  scrolls inside its card with a visible hint, and the confusion matrix and
  feature/benchmark cards stack cleanly.

Note: this repo does not contain the Playwright test harness or screenshots; they were
run from a temporary directory during verification.

## Troubleshooting

- **"Cannot reach the backend"** — make sure the Spring Boot backend is running on
  port 8080 (`backend/mvnw.cmd spring-boot:run`), or set `VITE_API_BASE_URL`.
- **"The AI service is offline"** — start FastAPI on 127.0.0.1:8000 first.
- **"The backend and AI service keys do not match"** — start both with the same
  `SERVICE_API_KEY` value.
- **Retake** — upload the same document again with a different optional seed (leave it
  empty for the default seed 42).

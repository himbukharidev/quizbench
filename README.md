# Quizbench

A study helper that turns a study document into a quiz and predicts the student's level
(**Fail / Average / Top**) from their quiz attempt with a deep neural network.

Pipeline: **upload study document -> markdown -> sentence chunks -> TF-IDF + K-Means topics
-> cloze multiple-choice quiz -> student attempt -> 7 features -> neural network prediction**.

The Python part (ML pipeline + FastAPI AI service), the Spring Boot backend, and the
React frontend are finished and tested.

## What is in this repo

```
backend/
  pom.xml, mvnw, mvnw.cmd           Spring Boot 3.5.16 project (Java 21, Maven wrapper)
  README.md                         backend endpoints, config, error codes, run steps
  src/main/java/com/mllab/backend/
    config/ domain/ repository/ dto/ client/ security/ exception/ service/ web/
  src/test/java/com/mllab/backend/  10 tests (MockMvc integration + JSON contract)
python-ai/
  step1_chunk_documents.py          sentence splitter helper
  step2_cluster_questions.py        chunk complexity helper
  step3_generate_quiz.py            cloze MCQs + quiz selection (3 easy / 4 medium / 3 hard)
  step5_train_classifier.py         LR / RF / Neural Network + 5-fold CV + ablation
  step8_make_charts.py              renders report charts (PNG) from metrics JSON
  charts/                           generated charts (safe output folder, separate from data)
  service/                          FastAPI AI service
    main.py                         endpoints + error handling
    document_loader.py              PDF / DOCX / MD / TXT -> (title, paragraphs)
    quiz_pipeline.py                steps 1-3 in memory for uploaded documents
    attempts.py                     grading + 7 attempt features
    errors.py                       shared error types
  tests/                            pytest suite (30 tests)
  data/
    attempts.csv                    10,000 simulated attempts (training dataset)
    docs/02_linear_regression.md    sample study document
    classifier_metrics.json         test metrics, CV and ablation
  models/student_classifier.joblib  trained neural network bundle
  requirements.txt                  pinned dependencies
frontend/                           React 19 + Vite + TypeScript single-page app
  README.md                         pages, scripts, env vars, design and test notes
  package.json, vite.config.ts, tsconfig.json, .env.example
  src/
    App.tsx, main.tsx
    styles/                         base design tokens and shared components
    lib/                            API client, types, storage, formatting
    hooks/                          document title, elapsed-time clock
    context/                        auth, system status, toasts
    components/                     AppShell, UploadTray, dialogs, badges, icons
    pages/                          Login, Dashboard, QuizOverview, Attempt, Result, History, Model, NotFound
PROJECT_CONTEXT.md                  handoff notes for continuing the project
REPORT.md                           full results and evidence
```

## Requirements

- Python 3.14 (tested), Windows PowerShell 5.1. On Windows use `py` if `python` is not on PATH.
- Java 21+ for the Spring Boot backend (Maven wrapper included, no system Maven needed)
- Node.js 20.19+ or 22.12+ and npm for the React frontend (tested with Node 24.15.0 / npm 11.12.1)
- Install Python dependencies from `python-ai/`:

```
py -m pip install -r requirements.txt
```

## Run the ML pipeline (from `python-ai/`)

```
py step5_train_classifier.py      # train the models, save model + data/classifier_metrics.json
py step8_make_charts.py           # rebuild charts/*.png from the metrics JSON
```

`step1`, `step2` and `step3` are helper modules used in memory by the FastAPI quiz
pipeline. Training uses fixed seed 42, so results are reproducible.
`step8` only reads the metrics JSON and writes PNG charts to `python-ai/charts/`
(data and models are never modified).

## Run the AI service (from `python-ai/`)

```
py -m uvicorn service.main:app --host 127.0.0.1 --port 8000
```

Interactive docs: http://localhost:8000/docs

Set an API key to protect the write/upload endpoints (recommended; keep the service on
localhost or behind Spring Boot):

```
$env:SERVICE_API_KEY="choose-a-secret"
py -m uvicorn service.main:app --host 127.0.0.1 --port 8000
```

When `SERVICE_API_KEY` is set, send the header `X-API-Key: <secret>` to
`POST /documents/quiz`, `POST /attempts`, and `POST /predict`.
`GET /health` and `GET /model/info` stay open.

### Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | service + model status |
| GET | `/model/info` | model architecture, full test metrics (per-class report + confusion matrices), CV, ablation |
| POST | `/documents/quiz` | upload a document (multipart `file`), optional `?seed=N` |
| POST | `/attempts` | grade answers + predict class |
| POST | `/predict` | predict class from 7 features directly |

Quiz upload accepts `.pdf`, `.docx`, `.md`, `.markdown`, `.txt` (max 10 MB).
Response contains `questions` (safe for the browser) and `answer_key`
(server-to-server only - Spring must strip it before sending anything to the client).

Every endpoint returns the same error shape:

```json
{"error": {"code": "...", "message": "...", "path": "/...", "timestamp": "...", "details": []}}
```

## Run the Spring Boot backend (from `backend/`)

Start the FastAPI service first (see above), then:

```
$env:SERVICE_API_KEY="choose-a-secret"
.\mvnw.cmd spring-boot:run
```

The backend runs on http://localhost:8080 and stores data in H2 at `backend/data/ml-lab.mv.db`.
No system Maven is needed (the Maven wrapper downloads Maven 3.9.16 once).
Use the same `SERVICE_API_KEY` value for the AI service and the backend.

Main endpoints (JWT bearer auth except register/login/health/model-info):

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `POST /api/documents/quiz` (multipart `file`, optional `?seed=N`) -> saves quiz, returns questions without answers
- `GET /api/quizzes`, `GET /api/quizzes/{id}`
- `POST /api/quizzes/{id}/attempts` -> start attempt (server records `startedAt`)
- `POST /api/attempts/{id}/submit` -> server-side timing, grading via FastAPI, saves result
- `GET /api/attempts/{id}`, `GET /api/attempts?quizId=`
- `GET /api/system/health`, `GET /api/system/model-info`

See `backend/README.md` for payloads, config variables and the full error-code table.
Backend tests: `.\mvnw.cmd test` (10 tests).

## Run the React frontend (from `frontend/`)

Start the AI service and backend first (with the same `SERVICE_API_KEY`), then
make sure Node is on PATH (see Requirements):

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173, create an account, upload a study document (PDF, DOCX,
MD, or TXT, max 10 MB), answer the quiz, submit, and see your score, predicted class
(Fail / Average / Top), class probabilities and review. Quizzes, attempts and results
are saved by the backend.

- Backend URL defaults to `http://localhost:8080`; override with `VITE_API_BASE_URL`
  in `frontend/.env.local` (see `frontend/.env.example`).
- `npm run build` creates the optimized build in `frontend/dist/`; `npm run preview`
  serves it on http://localhost:4173. `npm run typecheck` checks types only.
- Pages: `/login` (login + create account), `/` dashboard and upload, `/quiz/:id`
  overview, `/attempt/:id` quiz (timer, answer sheet, keyboard shortcuts), `/result/:id`,
  `/history`, `/model` (model report: architecture, accuracy, per-class scores, confusion
  matrix, cross-validation, ablation, and real benchmarks), plus a not-found page.

See `frontend/README.md` for pages, design notes, storage keys and verification details.

## Tests

Python (from `python-ai/`):

```
py -m pytest
```

30 tests. The suite covers the quiz mix, seed-based retakes, PDF/DOCX/TXT/MD loading
(incl. a slide-deck style multi-page PDF), upload errors, grading scenarios
(Top/Average/Fail/unanswered), validation errors, 404/500 handling, the 503
model-not-loaded path, and API-key enforcement.

Backend (from `backend/`):

```
.\mvnw.cmd test
```

10 tests (MockMvc integration + JSON contract).

Frontend (from `frontend/`):

```
npm run typecheck
npm run build
```

Both pass. A live browser end-to-end test (Playwright driving Edge against the real
FastAPI service, backend jar and Vite dev server) also passed during development; the
temporary test script and screenshots are not part of the repo.

## Honest notes about the results

- The main classifier is trained on **10,000 simulated attempts** (90.30% test accuracy,
  89.86% 5-fold CV). The labels come from a simulated hidden ability, so the score
  reflects synthetic data rather than real students.
- Model comparison on the same split: Logistic Regression 90.35%, Random Forest 90.00%,
  Neural Network 90.30% (the app always loads the neural network).
- No real student dataset is included in this copy of the repo; the numbers above are
  the only benchmark results reproduced by the current files.

## Frontend notes and limits

- The auth JWT is stored in `localStorage` (`quizbench.auth.v1`); there is no refresh
  token, so users log in again when it expires (default 720 minutes).
- In-progress attempt answers live in `sessionStorage`; official timing is always
  computed by the backend on submit.
- The frontend is a client-side-routed SPA. For production, serve `dist/` with a
  fallback to `index.html`, set `VITE_API_BASE_URL` at build time, and add the deployed
  origin to `APP_CORS_ALLOWED_ORIGINS`.
- The backend still uses the local H2 file database (swap via datasource env vars if
  needed).

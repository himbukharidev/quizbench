# PROJECT_CONTEXT.md

> **For a new AI session:** read this file first. It is the full handoff of the "ML Final lab"
> project so work can continue exactly where it stopped (last updated: 2026-12-27).
> Talk to the user in **very simple, plain language** (short answers, small words, examples).

## 1. What the project is

A document-study + quiz + student-level prediction platform ("ML Final lab"):

1. A student/teacher **uploads a study document** (PDF, DOCX, MD, TXT).
2. The system converts it to markdown, splits it into **sentence chunks**, groups them into
   topics with **TF-IDF + K-Means**, picks the most central sentences, turns them into
   **cloze MCQs** (one word blanked), and builds a **10-question quiz**
   (target mix: 3 hard / 4 medium / 3 easy).
3. The student answers the quiz; the server grades it, computes **7 attempt features**,
   and a **4-hidden-layer neural network** predicts the student class: **Fail / Average / Top**.
4. Stack: **React frontend -> Spring Boot (Java) REST backend -> Python FastAPI AI service**.

### User requirements (hard constraints)
- Neural network must have **at least 4 hidden layers** (ours: 64 -> 32 -> 16 -> 8).
- Hidden activations **sigmoid** (sklearn `activation="logistic"`), output **softmax**, optimizer **Adam**.
- Accuracy **>= 95%** and dataset **>= 5,000 entries**.
- User wanted a "real dataset" but real data does not reach 95%; decision made to use the
  **6,000 simulated attempts (98.9%)** as the main model and report real benchmarks separately
  (UCI 86.1%, OULAD 88.2% RF).

### User preferences
- Wants **very simple language** (short answers, small words, examples).
- Asks a lot of concept questions (what is K, TF-IDF, clusters, why LR/RF if we have DNN).
- Does not want extra datasets downloaded (settled on simulated 6k + UCI benchmark; OULAD
  files were already present and are now used as an optional second benchmark).
- Wanted the full web stack built; it is now complete and tested.
- Never commit to git unless the user explicitly asks; git init was requested as part of the
  improvement list.

## 2. Current status (2026-12-27)

| Part | Status |
|---|---|
| ML pipeline (steps 1-7 scripts) | DONE, reproducible, artifacts saved |
| Main classifier (NN 98.9%) | DONE, trained + saved |
| Real UCI benchmark (86.1%) | DONE, trained + saved (not used by app) |
| Real OULAD benchmark (88.2% RF) | DONE (metrics JSON only, not used by app) |
| FastAPI AI service (`python-ai/service/`) | DONE + tested (quiz generation, grading, prediction, `/model/info` with full metrics + real benchmarks, API key, global exception handlers) |
| Automated tests (`python-ai/tests/`) | DONE, **31 passed** |
| Report charts (`python-ai/charts/`, 9 PNGs) | DONE via `step8_make_charts.py` (separate output folder; data/models untouched) |
| README / REPORT / pinned requirements / .gitignore | DONE |
| Git repo | `git init` run; no commit unless user asks |
| Spring Boot backend (`backend/`) | DONE (auth/JWT, upload, quizzes, attempts, results, history; **10 tests**; live smoke vs FastAPI OK) - see section 5b |
| React frontend (`frontend/`) | DONE + verified (React 19, Vite 8, TypeScript 7; all pages incl. `/model` model report, CSS, responsive; typecheck + build pass; live browser E2E passed) - see section 5c |
| Build tooling | Maven wrapper `backend/mvnw.cmd` (Maven 3.9.16, Spring Boot 3.5.16, Java 23) works; portable Node 26.15.1 + npm 11.21.3 at `.tools/node-v26.15.1-win-x64` (gitignored, not on PATH) |
| PDF -> markdown conversion | DONE inside FastAPI (`service/document_loader.py`), incl. slide-deck PDF test |

### Environment
- Windows 10/11, PowerShell 5.1, workspace: `C:\Users\BILAL\Desktop\ML Final lab`.
- Python **3.15.0** (installed at `C:\Users\BILAL\AppData\Local\Python\pythoncore-3.15-64`).
- Pinned Python packages (`python-ai/requirements.txt`): pandas 3.0.6, scikit-learn 1.9.1,
  numpy 2.5.4, joblib 1.6.0, fastapi 0.168.4, uvicorn 0.58.0, httpx 0.29.0,
  python-multipart 0.0.37, pypdf 7.4.2, python-docx 1.2.0, matplotlib 3.11.2, pytest 9.2.0.
- Also installed in the env: nltk 3.10.4 (NO tagger data; network to GitHub blocked),
  pymupdf 1.28.2 (used only for an ad-hoc slide-deck smoke test).
- Java **23.0.1** installed. **No system Maven, no Gradle, no system Node/npm.**
  Spring Boot **3.5.16**; Maven **3.9.16** via Maven wrapper (`backend/mvnw.cmd`, downloads to
  `~/.m2/wrapper`; a local copy was also extracted to gitignored `.tools/apache-maven-3.9.16`
  for bootstrapping). Spring Boot deps are in `~/.m2/repository`.
- Node **26.15.1** + npm **11.21.3** are available as a portable unpacked copy at
  `C:\Users\BILAL\Desktop\ML Final lab\.tools\node-v26.15.1-win-x64` (gitignored, NOT on PATH).
  Every Node/npm command needs this prefix in PowerShell:
  `$env:Path = "C:\Users\BILAL\Desktop\ML Final lab\.tools\node-v26.15.1-win-x64;$env:Path"`.
  Frontend deps are installed in `frontend/node_modules` (gitignored).
- Network: PyPI reachable (pip works); **repo.maven.apache.org reachable** (Maven + Spring Boot
  deps download fine); raw.githubusercontent / jsdelivr / general downloads blocked.

## 3. Repo layout

```
README.md                         run steps, endpoints, honest notes
REPORT.md                         full evidence: models, CV, confusion matrices, ablation, UCI, OULAD
PROJECT_CONTEXT.md                this handoff file
.gitignore                        ignores backend/target, backend/data, .tools, frontend/node_modules, frontend/dist, logs
backend/                          Spring Boot backend (Java 23, Boot 3.5.16, Maven wrapper)
  pom.xml, mvnw, mvnw.cmd, .mvn/
  README.md                       backend API, config, error codes, run steps
  src/main/java/com/mllab/backend/
    BackendApplication.java
    config/     AppConfig (Clock), AiClientConfig (RestClient), SecurityConfig (JWT/CORS)
    domain/     User, Document, Quiz, Question, AnswerKey, Attempt, AttemptResult, AttemptStatus
    repository/ UserRepository, DocumentRepository, QuizRepository, AttemptRepository
    dto/        error/ErrorResponse; auth/AuthDtos; quiz/QuizDtos; attempt/AttemptDtos; ai/AiDtos
    client/     AiServiceClient, AiServiceException
    security/   AuthPrincipal, JwtService, JwtAuthenticationFilter
    exception/  ApiException, GlobalExceptionHandler
    service/    AuthService, QuizService, AttemptService
    web/        AuthController, QuizController, AttemptController, SystemController
  src/main/resources/application.yml
  src/test/java/com/mllab/backend/  BackendApiIntegrationTest, AiDtosJsonTest, MutableClock, TestClockConfig
  src/test/resources/application.yml
frontend/                         React 19 + Vite 8 + TypeScript 7 single-page app
  README.md                       pages, scripts, env vars, design notes, verification
  package.json, package-lock.json, vite.config.ts, tsconfig.json, index.html, .env.example
  public/favicon.svg
  src/
    App.tsx, main.tsx, vite-env.d.ts
    styles/base.css               design tokens, reset, shared buttons/fields/badges/dialogs/toasts
    lib/                          types, api, storage, attemptSession, format, errors
    hooks/                        useDocumentTitle, useElapsedSeconds
    context/                      AuthContext, SystemStatusContext, ToastContext
    components/                   AppShell(+css), UploadTray(+css), ConfirmDialog, Feedback,
                                  ClassBadge, Difficulty, ClozeText, Logo, Icons, ScrollToTop
    pages/                        LoginPage(+css), DashboardPage(+css), QuizOverviewPage(+css),
                                  AttemptPage(+css), ResultPage(+css), HistoryPage(+css),
                                  ModelPage(+css), NotFoundPage
.tools/                           portable local Maven 3.9.16 + Node 26.15.1 (gitignored)
python-ai/
  requirements.txt                pinned deps (incl. pytest)
  step1_chunk_documents.py
  step2_cluster_questions.py
  step3_generate_quiz.py
  step4_simulate_attempts.py
  step5_train_classifier.py
  step6_train_real_classifier.py
  step7_train_oulad_classifier.py
  step8_make_charts.py              metrics JSON -> PNG charts (matplotlib Agg, no data changes)
  charts/                           generated PNGs: 01_class_distribution ... 09_oulad_confusion_matrix
  tests/
    __init__.py, conftest.py (session TestClient), utils.py (PDF/deck/DOCX/TXT builders)
    test_document_loader.py, test_quiz_pipeline.py, test_service.py
  data/
    docs/01_intro_to_ml.md ... 05_neural_networks.md   (5 fixed-pattern sample docs)
    chunks.csv (96 chunks)          question_bank.csv (20 candidates)
    cluster_summary.csv             k_selection.csv
    questions.csv (18 questions)    quiz.json (selected 10-question quiz, has answers)
    attempts.csv (6000 simulated)   classifier_metrics.json
    real/  (UCI files, students_labeled.csv, real_classifier_metrics.json, zips)
    oulad/ (studentInfo, studentAssessment, assessments, courses, vle, studentRegistration,
            oulad_classifier_metrics.json; studentVle.csv is missing)
  models/
    student_classifier.joblib       (main model = neural network, dict bundle)
    real_student_classifier.joblib  (UCI benchmark model = logistic regression)
  service/
    __init__.py
    errors.py             (ModelNotLoadedError, PredictionError, DocumentError)
    document_loader.py    (PDF/DOCX/MD/TXT -> fixed-pattern markdown -> (title, paragraphs))
    quiz_pipeline.py      (in-memory steps 1-3 -> quiz dict with public questions + answer_key)
    attempts.py           (grade answers + build 7 features, same formulas as step 4)
    main.py               (FastAPI app, endpoints, API key, global exception handlers)
```

## 4. ML pipeline details

### Fixed document format (step 1)
```
# Document Title
## Section Heading
Paragraph sentences...
```
- Blank lines flush the current paragraph (added 2026-12-23; sample docs unchanged because
  their blank lines sit right after headings).
- Paragraphs split into sentences on `(?<=[.!?])\s+` -> chunks with metadata
  `doc_id, doc_title, section, chunk_id, text, word_count`.
- 5 sample docs -> 96 chunks (identical hash before/after the blank-line change).

### Clustering & question selection (step 2)
- TF-IDF: `TfidfVectorizer(stop_words="english", sublinear_tf=True, max_df=0.5, min_df=2)`
  -> vocab 140 on the sample docs.
- K-Means (`random_state=42, n_init=10`) for K=4..10 chosen by **silhouette** on rows with
  `min_cluster_size >= 2`, sort by `silhouette desc, k asc`. On the 5 sample docs **K=10**
  (silhouette 0.0438) beats K=8 (0.0436). `k_selection.csv`: k4 .0327, k5 .0289, k6 .0311, k7 .0333,
  k8 .0436, k9 .0429, k10 .0438.
- Most central chunks = highest cosine similarity to cluster centroid -> top **2 per cluster**
  = 20 candidates; top 12 cluster terms saved in `cluster_summary.csv`.
- Complexity = `0.5*z(word_count) + 0.5*z(mean IDF)`; tiers via
  `pd.qcut(rank, 3, labels=["easy","medium","hard"])`.

### MCQ generation (step 3)
- Drop pronoun-dependent sentences (starts with it/this/they/... or < 8 words) -> 2 dropped
  (18 questions left).
- Blank is the most topic-specific **noun/technical word**: candidates filtered by
  `is_noun_like` / `noun_words` (NLTK `pos_tag` when tagger data is present, otherwise
  offline heuristic with `NOUN_SUFFIXES` incl. "ing", `ADJECTIVE_SUFFIXES`,
  `DETERMINERS_BEFORE` (no "most"), `PREPOSITIONS_BEFORE`, `NOT_NOUNS`, intensifier check).
  Unique, len>=4, in IDF vocab, prefer cluster top terms, highest IDF then longest.
- Distractors: 3 words from other clusters' terms (`NOT_DISTRACTORS` filter), nearest IDF,
  not in sentence, not in cluster terms, no shared 4-char prefix. `random.Random(42)`.
- `select_quiz(questions, target_total)`:
  - Primary DP picks one question per cluster reaching exact target mix
    `TARGET_MIX = {"hard": 3, "medium": 4, "easy": 3}`.
  - New `_fallback_select(questions, target_total)`: if DP cannot reach the target, pick top
    centrality questions per tier (3 hard / 4 medium / 3 easy), trim/fill by centrality.
  - `build_question` now also stores `complexity` in the internal question dict (not written
    to CSV/JSON outputs; used by the service's tier-balancing fallback).
- `data/quiz.json`: quiz_id `quiz_001`, title "Machine Learning Study Quiz", 10 questions
  with `answer_index`, `answer`, `source_text` (server-side only!). Hash unchanged after
  step 3 changes: `28FE69FA06900244C0CDCD0665F33AC0`.

### Simulation (step 4) -> `data/attempts.csv` (6,000 rows)
- `N_STUDENTS=6000`, `RANDOM_SEED=42`.
- 3 true ability bands sampled evenly: Fail (0.10-0.38), Average (0.48-0.68), Top (0.78-0.96).
- Per question: `p(correct) = sigmoid(20.0 * (ability - threshold))`, thresholds
  easy 0.30 / medium 0.50 / hard 0.70.
- Time: `mean = BASE_TIME[tier] + 30*(0.6 - ability)`; BASE_TIME easy 22, medium 32, hard 45;
  `max(8.0, gauss(mean, 5.0))`.
- Saved features: `score_pct, weighted_score, easy_accuracy, medium_accuracy, hard_accuracy,
  missed_easy, avg_time_sec` + `label`.
- Class counts: Top 2035, Average 1988, Fail 1977. Weights: easy 1, medium 2, hard 3.
  - `score_pct = round(100*correct/total, 1)`
  - `weighted_score = round(weighted_correct/weighted_total, 4)`
  - per-tier accuracy = `round(correct_tier/total_tier, 3)` (0.0 if tier absent)
  - `missed_easy = easy_total - easy_correct`
  - `avg_time_sec = round(mean(times), 2)`
- `data/attempts.csv` identical to pre-change backup (md5 `1D3B7BDF947BB4D74CA105B34DA6B887`).

### Supervised training (step 5) -> `models/student_classifier.joblib`
- Split: **80/20 stratified** (`TEST_SIZE=0.2, random_state=42`) -> 4,800 train / 1,200 test.
- Features (7): `score_pct, weighted_score, easy_accuracy, medium_accuracy, hard_accuracy,
  missed_easy, avg_time_sec`. StandardScaler for LR/NN.
- Helpers: `build_nn_pipeline()`, `build_candidates()`, `cross_validate_model()`,
  `run_ablation()`. Metrics JSON now includes `cross_validation` and `ablation`.
- Models compared on the same split:

| Model | Accuracy | Macro F1 |
|---|---|---|
| Logistic Regression (baseline) | 0.9858 | 0.9858 |
| Random Forest (300 trees, min_samples_leaf=3) | 0.9883 | 0.9883 |
| **Neural Network (MLP)** | **0.9892** | **0.9891** |

- 5-fold StratifiedKFold CV (all attempts, shuffle, seed 42):
  LR 0.9878 +- 0.0041 (F1 0.9878 +- 0.0041);
  RF 0.9870 +- 0.0027 (F1 0.9870 +- 0.0027);
  NN 0.9880 +- 0.0042 (F1 0.9880 +- 0.0043).
- Ablation (NN, same split): all features 0.9892 / F1 0.9891; without `avg_time_sec`
  0.9617 / 0.9614; `score_pct` only 0.9617 / 0.9614.
- Winner: **neural_network**. Saved bundle dict:
  `{features, classes: ["Fail","Average","Top"], model, model_name: "neural_network", hidden_layers: [64,32,16,8]}`.
- NN config: `MLPClassifier(hidden_layer_sizes=(64,32,16,8), activation="logistic", solver="adam",
  alpha=0.01, max_iter=800, random_state=42)` inside `Pipeline(StandardScaler, MLP)`.
  Output `out_activation_ == "softmax"`. Input layer 7 neurons; 4 hidden layers; 3 output neurons.
  3,283 learnable parameters.
- LR and RF are **only baselines** in the report; the app saves/loads **only the NN**.

### Real UCI benchmark (step 6) -> `models/real_student_classifier.joblib`
- UCI Student Performance (ID 320): `student-mat.csv` 395 + `student-por.csv` 649 = 1,044 rows.
- Labels from G3 (out of 20): Fail `<10` (230), Average `10-14` (610), Top `>=15` (204).
- Features: `G1, G2, failures, absences, studytime`. Split 835/209.
- LR = RF = accuracy 0.8612, macro F1 0.8432 -> `selected_model = logistic_regression` (max keeps first).

### Real OULAD benchmark (step 7) -> `data/oulad/oulad_classifier_metrics.json`
- Source files in `data/oulad/` (`studentInfo`, `studentAssessment`, `assessments`,
  `studentRegistration`; `studentVle.csv` missing so no click-stream features).
- 32,593 student-module rows. Labels: Fail = Fail+Withdrawn (17,208), Average = Pass (12,361),
  Top = Distinction (3,024).
- 9 features: `weighted_score, mean_score, submission_rate, late_rate, avg_days_early,
  exam_submitted, prev_attempts, studied_credits, late_registration`. 6,750 rows had no
  submissions (zero-filled features). `weighted_score = sum(score*weight)/sum(all module weights)`.
- Split 26,074 / 6,519. CV 5-fold:
  LR 0.8477 +- 0.0030 (F1 0.7496), RF 0.8813 +- 0.0028 (F1 0.8049).
  Test: LR accuracy 0.848 / F1 0.758; RF accuracy 0.882 / F1 0.804. Selected: random_forest.
- RF confusion matrix: `[[3186,254,2],[92,2238,142],[0,276,329]]`; Top recall 0.54, F1 0.61.
- Benchmark/discussion only; no model file saved, not loaded by the service.

## 5. FastAPI AI service (DONE)

Run from `python-ai/`:
```
uvicorn service.main:app --host 127.0.0.1 --port 8000      # docs at http://localhost:8000/docs
```
Optional API key: set env `SERVICE_API_KEY`; if non-empty, `X-API-Key` header is required on
`/documents/quiz`, `/attempts`, `/predict` (401 `http_error` if missing/wrong; constant-time
compare via `secrets.compare_digest`). `/health` and `/model/info` stay open.

Loads the NN on startup (lifespan). All endpoints:

### `GET /health`
-> `{"status":"ok","model_loaded":true,"model_name":"neural_network","features":[...]}`

### `GET /model/info`
-> `{model_loaded, model_name, model_file, features, classes, hidden_layers: [64,32,16,8],
architecture{input_units:7, hidden_layers, output_units:3, hidden_activation:"sigmoid",
output_activation:"softmax", optimizer:"adam", alpha:0.01, max_iter:800}, parameter_count: 3283,
training{total_attempts, train_size, test_size, features},
class_counts{Top:2035, Average:1988, Fail:1977},
test_metrics{selected_model:"neural_network", results{model:
{accuracy, macro_f1, labels:["Fail","Average","Top"], confusion_matrix:3x3,
report{accuracy, per-class precision/recall/f1-score/support, macro avg, weighted avg}}}},
cross_validation{scheme, results{model: accuracy_mean/std, macro_f1_mean/std, folds}},
ablation{all_features, without_avg_time_sec, score_pct_only},
real_benchmarks[{key, dataset, rows, train_size, test_size, class_counts, selected_model,
accuracy, macro_f1, note}]}`.
Reads `data/classifier_metrics.json` (`_load_metrics`; `test_metrics` is `null` if missing) and
real benchmark files via `_read_metrics_file`/`_load_real_benchmarks`:
`data/real/real_classifier_metrics.json` (UCI selected logistic regression, accuracy 0.8612,
macro F1 0.8432) and `data/oulad/oulad_classifier_metrics.json` (OULAD selected random_forest,
accuracy 0.8825, macro F1 0.8043); missing benchmark files are skipped.

### `POST /documents/quiz` (multipart form field `file`, optional query `?seed=N`)
- Accepts `.pdf`, `.docx`, `.md`, `.markdown`, `.txt` (max 10 MB; early `file.size` check in
  `main.py` -> 413; empty -> 422).
- `document_loader.load_document` -> `(title, [(section, paragraph)])`.
  - MD parsed directly; TXT/PDF heuristically: first line = title if `<= 100` chars and
    `<= 16` words else filename stem; short title-case lines = headings, hyphen line-break
    repair, page-number lines skipped, bullet prefixes (`-`, `*`, en/em dash, unicode bullet)
    stripped, blank lines flush paragraphs, headings by `looks_like_heading`
    (<= 8 words, no terminal punctuation, >= 60% significant words capitalized).
  - PDF: pypdf; pages joined with blank lines; scanned/empty PDFs -> 422 explaining unsupported.
  - DOCX: Title style -> `# `, Heading* style -> `## `, fallback title = filename stem.
- `quiz_pipeline.generate_quiz(title, paragraphs, seed=None)` runs in-memory steps 1-3
  (same constants as scripts; K clamped to `min(10, n_chunks//2)` and needs >= 8 chunks).
  `seed` controls `random.Random` for distractors + option order (default `RANDOM_SEED = 42`);
  same seed = identical quiz, different seed = same question ids/blanks, different options/answers.
- Tier balancing fallback: if built questions >= 10 but natural selection mix != TARGET_MIX,
  `_balance_difficulties()` re-labels lowest 3 complexity as easy, highest 3 as hard, rest
  medium, then `select_quiz` returns exact 3/4/3. (Does not affect sample-doc artifacts.)
- Response (`QuizResponse`):
```json
{
  "document_id": "uuid",
  "title": "Introduction to Machine Learning",
  "question_count": 10,
  "difficulty_mix": {"hard": 3, "medium": 4, "easy": 3},
  "questions": [{"question_id": "Q07", "difficulty": "easy", "question": "... _____ ...", "options": ["...", "...", "...", "..."]}],
  "answer_key": {"Q07": {"correct_index": 2, "answer": "...", "source_text": "..."}}
}
```
- WARNING: `answer_key` is **server-to-server only** - Spring must store it and strip it
  before the browser. Public `questions` contain no answers/answer_index/source_text.
- Question ids are `Q01..Qnn` of the built questions before quiz selection (not necessarily contiguous).
- Verified in-memory pipeline reproduces `data/chunks.csv` and `data/quiz.json` **exactly** for the
  5 sample docs combined (test `test_chunks_and_quiz_match_saved_artifacts`).
- Single docs: 01_intro -> 9 qs (2 hard/3 medium/4 easy; only 9 valid questions);
  02-05 -> 10 qs exact 3/4/3. 7-slide multi-page PDF deck -> 10 qs exact 3/4/3, title from
  first slide, bullet markers stripped.

### `POST /attempts`
Request:
```json
{"answers": [
  {"question_id": "Q07", "difficulty": "easy", "correct_index": 2, "selected_index": 1, "time_sec": 14.2}
]}
```
- `selected_index` may be `null` (unanswered -> counted wrong). 1-50 answers. `extra="forbid"`.
- `attempts.grade_answers` computes the 7 features exactly as step 4 (weights 1/2/3,
  `avg_time_sec` min 0.01).
- Response (`AttemptResponse`): `total_questions, correct_count, wrong_count, score_pct,
  weighted_score, avg_time_sec, features{7}, predicted_class, probabilities{Fail,Average,Top},
  results[{question_id, correct, correct_index, selected_index}]`.

### `POST /predict`
Body = 7 features (strict ranges: score_pct 0-100, *accuracy 0-1, missed_easy 0-10 (was <=3 when
the quiz has 3 easy questions), avg_time_sec (0, 3600]). -> `{"label": "...", "probabilities": {...}}`.

### Global exception handling (one JSON shape)
```json
{"error": {"code": "...", "message": "...", "path": "/...", "timestamp": "ISO-UTC", "details": [...]}}
```
| Case | Status | Code |
|---|---|---|
| Model file missing/not loaded | 503 | `model_not_loaded` |
| Model fails while predicting | 500 | `prediction_failed` (generic message, detail logged) |
| Pydantic/body validation (bad/extra/missing field) | 422 | `validation_error` + `details[{field,message,type}]` |
| Document errors (`DocumentError`) | 415 unsupported type, 413 >10MB, 422 invalid/empty/too-short | `unsupported_file_type`, `file_too_large`, `invalid_document`, `document_too_short`, `quiz_generation_failed` |
| Unknown route / HTTPException (incl. 401 API key) | 4xx | `http_error` |
| Any unhandled exception | 500 | `internal_server_error` (logged, no trace leaked) |

## 5b. Spring Boot backend (DONE 2026-12-27, lives in `backend/`)

Run (start FastAPI first with the **same** `SERVICE_API_KEY`):
```
cd backend
$env:SERVICE_API_KEY="choose-a-secret"
.\mvnw.cmd spring-boot:run          # http://localhost:8080, H2 file DB backend/data/ml-lab.mv.db
.\mvnw.cmd test                     # 10 tests (8 MockMvc integration + 2 JSON contract)
```
Config env vars: `SERVER_PORT` (8080), `AI_SERVICE_BASE_URL` (http://127.0.0.1:8000),
`SERVICE_API_KEY` (also sent as `X-API-Key` to FastAPI when non-empty), `APP_JWT_SECRET`
(>= 32 bytes; dev default in application.yml, override in real use), `APP_JWT_EXPIRATION_MINUTES`
(720), `APP_CORS_ALLOWED_ORIGINS` (default localhost:5173/3000/127.0.0.1:5173), plus standard
`SPRING_DATASOURCE_URL` etc. H2 console disabled, `ddl-auto=update`, `open-in-view=false`.

Stack: Spring Boot 3.5.16, Java 23, starters web/validation/data-jpa/security, H2, jjwt 0.12.6.
AI HTTP client: `RestClient` + `JdkClientHttpRequestFactory` forced to HTTP/1.1 (connect 5 s,
read 120 s) with optional default `X-API-Key` header. **Gotcha fixed:** explicit
`org.reactivestreams:reactive-streams` dependency is required at runtime for RestClient class
loading (unit tests mocked the client so only the live smoke test caught it).

Entities (`domain/`):
- `User` (username lowercase unique, displayName, BCrypt passwordHash, role STUDENT, createdAt)
- `Document` (owner, originalFilename, title, contentType, sizeBytes, uploadedAt)
- `Quiz` (owner, document one-to-one unique, title, counts hard/medium/easy, seed, externalDocumentId,
  createdAt, questions @OneToMany cascade)
- `Question` (quiz, sort_order, question_code e.g. `Q07` unique per quiz, difficulty,
  question_text, options @ElementCollection table `question_options` w/ option_order,
  embedded `AnswerKey(correctIndex, answer, sourceText)`)
- `Attempt` (quiz, owner, status IN_PROGRESS/SUBMITTED, @Version optimistic lock, startedAt,
  submittedAt, total/correct/wrong, scorePct, weightedScore, avgTimeSec, predictedClass,
  featuresJson, probabilitiesJson, results @OneToMany cascade)
- `AttemptResult` (attempt, question, sort_order, selectedIndex nullable, is_correct, timeSec)

Endpoints (auth = `Authorization: Bearer <jwt>`):
- `POST /api/auth/register` (no auth) -> 201 `{token, tokenType:"Bearer", expiresInSeconds, user}`;
  username 3-30 `[A-Za-z0-9_.-]` stored lowercase, password 8-100, displayName optional.
  Duplicate -> 409 `username_taken`; bad body -> 422 `validation_error`.
- `POST /api/auth/login` (no auth) -> 200 same shape; wrong -> 401 `invalid_credentials`.
- `GET /api/auth/me` -> UserDto `{id, username, displayName, role, createdAt}`.
- `POST /api/documents/quiz?seed=N` (auth, multipart `file`, max 10 MB) -> 201
  `{id, documentId, title, questionCount, difficultyMix{hard,medium,easy}, createdAt,
  questions[{questionId,difficulty,question,options}]}`. Empty -> 422 `invalid_document`,
  >10 MB -> 413 `file_too_large`, `seed<0` -> 422. Calls FastAPI `POST /documents/quiz`,
  validates response (non-empty, unique ids, difficulty easy/medium/hard, 4 non-blank options,
  answer key with correctIndex 0-3) -> invalid = 502 `ai_service_error`. Persists
  Document+Quiz+Questions+AnswerKey. Only DTOs are returned -> answer key never leaks.
- `GET /api/quizzes` -> own quiz summaries (newest first).
- `GET /api/quizzes/{quizId}` -> own public quiz; other user -> 404 `quiz_not_found`.
- `POST /api/quizzes/{quizId}/attempts` -> 201 `{attemptId, quizId, title, questionCount,
  startedAt, questions[]}`; status IN_PROGRESS, `startedAt` = server clock.
- `POST /api/attempts/{attemptId}/submit` body `{answers:[{questionId, selectedIndex 0..3|null}]}`:
  - missing questionId in payload = unanswered (`selectedIndex` null); empty `answers` list allowed;
  - unknown/duplicate questionId -> 422 `validation_error` details type `unknown_question` /
    `duplicate_question`; selectedIndex outside 0..3 / wrong type -> 422 bean validation;
  - **server-side timing**: elapsed = `receivedAt` (server clock) - `startedAt`, per-question
    `time_sec` = min(3600, elapsed / questionCount) sent for every stored question;
  - grading payload built from stored `Question` (difficulty + answerKey.correctIndex) - client
    can never supply difficulty/correct_index/time;
  - AI call happens **outside** the DB transaction; AI error leaves attempt IN_PROGRESS so it can
    be retried; success saves summary + featuresJson + probabilitiesJson + predictedClass +
    AttemptResult per question (selectedIndex, correct, timeSec); returns `AttemptResultResponse`
    with review fields (`correctIndex`, `answer`, `sourceText`) only now.
- `GET /api/attempts/{attemptId}` -> saved result (owner only; IN_PROGRESS -> 409
  `attempt_in_progress`; other user -> 404 `attempt_not_found`).
- `GET /api/attempts?quizId=` -> submitted attempt history (newest first, optional quiz filter;
  unknown quizId -> 404 `quiz_not_found`).
- `GET /api/system/health` (public) -> `{service, status: ok|degraded, ai_service_reachable, ai}`.
- `GET /api/system/model-info` (public) -> proxies FastAPI `/model/info`.

Result DTO (`AttemptResultResponse`): `{attemptId, quizId, quizTitle, totalQuestions,
correctCount, wrongCount, scorePct, weightedScore, avgTimeSec, features, predictedClass,
probabilities, durationSec, startedAt, submittedAt, results[{questionId, difficulty, question,
options, correct, correctIndex, selectedIndex, answer, sourceText}]}`.

Security: stateless JWT filter (subject = user id, claims username/role, user reloaded from DB
each request, `AuthPrincipal` record), CSRF disabled, BCrypt, dummy hash check for unknown
usernames, 401 `unauthorized` / 403 `forbidden` JSON via entry point/denied handler, CORS bean.
Public: `/api/auth/register`, `/api/auth/login`, `/api/system/health`, `/api/system/model-info`,
`/error`; all other `/api/**` need a valid JWT. `UserDetailsServiceAutoConfiguration` excluded.

Errors: `GlobalExceptionHandler` emits the same shape as FastAPI:
`{"error":{"code","message","path","timestamp","details"?}}`. Covers validation (422 with
details[{field,message,type}]), malformed JSON, type mismatch, missing part/param, auth, 404/405,
413 (`MaxUploadSizeExceededException` too), 409 data integrity / optimistic lock, 415, 500
generic (logged, no trace). `AiServiceClient` parses FastAPI error JSON into
`AiServiceException(status, code, message)`; handler forwards 4xx (e.g. 415
`unsupported_file_type`, 422 `invalid_document`/`document_too_short`) and 5xx (503
`model_not_loaded`, 500 `prediction_failed`), maps FastAPI 401/403 -> 502 `ai_service_auth_error`,
connection failure -> 503 `ai_service_unavailable`.

Tests (`backend/src/test/java/com/mllab/backend/`): `BackendApiIntegrationTest` (8 tests,
`@SpringBootTest` + `@AutoConfigureMockMvc` + `@MockitoBean AiServiceClient` + `TestClockConfig`
`MutableClock` fixed at 2026-01-01T10:00:00Z, H2 mem `create-drop`, DB cleaned in @BeforeEach)
and `AiDtosJsonTest` (2 tests, snake_case serialization/deserialization contract). Covers:
register/login/me/validation/JWT errors; upload + stored answer key + no answer-key leak;
per-user isolation; empty/oversized uploads; AI error mapping (415/unreachable/401->502/invalid
response); seed forwarding; full attempt lifecycle (advance clock 150 s -> every time_sec 15.0,
captured payload verified against stored key, unanswered/omitted -> null); resubmit 409; empty
answers allowed; AI failure keeps attempt retryable; history + filters; system endpoints;
404/405/401 routing.

Live smoke (`SMOKE_OK`, 2026-12-27): uvicorn FastAPI on 127.0.0.1:8000 with
`SERVICE_API_KEY=smoke-secret` + packaged backend jar on port 18080 with in-memory H2. Registered
user, uploaded `02_linear_regression.md` -> 10 questions, 3/4/3, no answer leak; started attempt,
waited ~3 s, submitted all selectedIndex 0 -> score 20.0, weighted 0.25, avgTime 0.32, predicted
Top 0.9978 (very fast server-side time looks strong to the simulated model - expected), result
fetch OK, history 1. `.zip` upload -> 415 `unsupported_file_type` forwarded. `/api/system/model-info`
-> hidden_layers 64,32,16,8, 3283 params, neural_network. Both processes stopped afterwards.

## 5c. React frontend (DONE 2026-12-27, lives in `frontend/`)

Stack: React 19.3.1, react-dom 19.3.1, react-router-dom 7.18.8, TypeScript 7.1.2,
Vite 8.4.6, `@vitejs/plugin-react` 6.4.0, `@fontsource-variable/{bricolage-grotesque,
instrument-sans,jetbrains-mono}` 6.x. No UI/CSS library. Scripts: `dev` (Vite 5173
strictPort), `build` (`tsc --noEmit && vite build`), `preview` (4173), `typecheck`.
Config: `VITE_API_BASE_URL` default `http://localhost:8080`; `frontend/.env.example`
added; env files are gitignored.

Run (from `frontend/`, after FastAPI + Spring are running with the same `SERVICE_API_KEY`):
```
$env:Path = "C:\Users\BILAL\Desktop\ML Final lab\.tools\node-v26.15.1-win-x64;$env:Path"
npm run dev          # http://localhost:5173
npm run typecheck
npm run build        # dist/
npm run preview      # http://localhost:4173
```

Routes (`src/App.tsx`):
- `/login` `LoginPage` — split-screen login / create-account toggle; client + server field errors.
- `/` `DashboardPage` — `UploadTray` (drag/drop or browse PDF/DOCX/MD/TXT max 10 MB,
  optional seed for retake), quiz list, system status chip, how-it-works card.
- `/quiz/:quizId` `QuizOverviewPage` — title, difficulty mix, rules, past attempts for that
  quiz, start/resume attempt.
- `/attempt/:attemptId` `AttemptPage` — outside `AppShell`; one question at a time, elapsed
  timer, progress, option cards, answer sheet, prev/next, keyboard `1`-`4` and
  `ArrowLeft`/`ArrowRight`, submit + leave native `<dialog>`, sessionStorage draft restore,
  `beforeunload` guard.
- `/result/:attemptId` `ResultPage` — score ring, predicted class, probability bars, dark
  "Model read" feature rows, `<details>` review with Missed/Correct filters, answer + source.
  Fresh tab reloads result via `GET /api/attempts/{id}`; small in-memory cache makes back
  navigation instant.
- `/history` `HistoryPage` — all attempts, `useDeferredValue` search, class filter, empty
  state + clear filters.
- `/model` `ModelPage` — full model report: at-a-glance test accuracy/macro F1/CV accuracy,
  honest simulated-data caveat, dark architecture card (layer flow 7→64→32→16→8→3, sigmoid/
  softmax/adam, 3,283 params, 6,000/4,800/1,200 training sizes, saved model path), class-wise
  precision/recall/F1/support with macro + weighted rows, 3×3 confusion matrix with row-share
  shading, ablation bars zoomed 90–100%, model comparison table with CV mean±std and LIVE
  badge, 7 feature descriptions, and UCI/OULAD real benchmark cards. Linked from AppShell
  sidebar/topbar (`NetworkIcon`) and the dashboard how-card.
- `*` `NotFoundPage` — friendly 404; unknown quiz/attempt renders an error panel.
Protected routes redirect to `/login` and return to `state.from`.
`types.ts` now defines `ModelInfo` plus `ClassScore`, `MetricsReport`, `ModelMetrics`,
`ModelArchitecture`, `ModelTraining`, `CrossValidation`, `AblationResult`, `RealBenchmark`.

API behavior (`src/lib/api.ts`): `fetch` wrapper with `AbortController` + 20 s timeout
(130 s for upload/submit); parses the shared `{"error":...}` envelope into
`ApiError(status, code, message, details)` and maps codes to plain messages; 401 calls the
logout hook. Upload uses multipart `FormData` + optional `?seed=`; submit sends only
`{questionId, selectedIndex|null}` (never difficulty, answers or time). `AuthContext`
stores `{token,user}` in localStorage `quizbench.auth.v1`, re-checks the token with
`GET /api/auth/me` on boot, keeps the token in memory for API calls. In-progress answers use
sessionStorage `quizbench.attempt.v1.<attemptId>`. Displayed timer starts from server
`startedAt`, but official timing is server-side on submit.

Design: "Quizbench" study workbench — dark navy blueprint-grid login art with headline
"Your notes, turned into a real quiz." (2 lines desktop + mobile, `max-width: 16ch`) and
bubble-sheet graphic; drafting-paper app background `#EEF1F5`; ink `#0B1B2B`; ultramarine
`#2447F0`; signal orange `#FF6B35`; Bricolage Grotesque display, Instrument Sans body,
JetBrains Mono numerics (self-hosted via `@fontsource-variable`, bundled by Vite). Desktop
navy sidebar `.spine`, mobile top bar + bottom tabs; specimen-tray uploader with scanline;
bubble-sheet answer palette; score ring + readout. Model report uses three tinted stat cards
(blue/green/orange), a dark blueprint-grid architecture card, white data cards with scrollable
tables, green/orange confusion shading, horizontal ablation bars, and real-benchmark cards.
Responsive from 390px with no page-level horizontal overflow; the comparison table scrolls
inside its card with a small mobile-only hint, and at 390px the class table fits all five
columns.

Performance/a11y: all pages lazy-loaded with per-page CSS; memoized rows/options/review/ring;
attempt state in `useReducer`; rAF timer hook re-renders only once per second;
`useDeferredValue` history search; `useTransition` filters; `AbortController` cleanup;
semantic landmarks, labels + error association, native `<dialog>`/`<details>`, live toasts,
`:focus-visible` rings, `prefers-reduced-motion`, document titles.

Verification: `npm run typecheck` and `npm run build` pass (64 modules; dist main JS
279.89 kB / 89.31 kB gzip, `ModelPage` chunk 18.31 kB / 5.10 kB gzip + lazy page chunks/CSS
+ bundled fonts). Python pytest -> 31 passed after the `/model/info` expansion. Live E2E ran
from temp folder `C:\Users\BILAL\AppData\Local\Temp\opencode\quizbench-e2e`
(`playwright-core` with Edge `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`,
`e2e.mjs`, `start-services.ps1`, `stop-services.ps1`, `pids.json`, `logs/`, `screenshots/`,
`e2e-result.json`, focused `model-check.mjs`). Final run: `E2E_OK` / `ALL CHECKS PASSED`,
then all three services were stopped. It covered: register/login validation/logout/persistence;
dashboard system chip and model-report link; model report desktop + mobile (details below);
upload `python-ai/data/docs/02_linear_regression.md` -> 10 questions 3/4/3; timer ticking;
shortcuts; click select/clear; answer sheet; submit/leave dialogs; submit -> result;
review filters (Missed 8/8, Correct 2/2); readout labels order; fresh-tab result GET;
past-attempt row; history search/empty/clear/class filter; not-found + `/quiz/999999`
error panel; mobile 390x844 every page with no horizontal overflow; mobile leave flow;
mobile login. Submitted all `selectedIndex=0`: score 20%, 2 correct / 8 missed, predicted
Top (Fail <0.1%, Average 0.2%, Top 99.8%). The invalid-ID checks intentionally produce two
HTTP 404s (`/api/attempts?quizId=999999`, `/api/quizzes/999999`); the E2E script tracks
them as expected and ignores generic browser 404 console noise.

Model report verification (`model-check.mjs` -> `MODEL_CHECK_OK`): desktop 1440 and mobile
390 no page overflow or element overflow outside `.table-scroll`; stats 98.92%, 98.91%,
98.80% ± 0.42%; 8 sections; 6 layer nodes (7/64/32/16/8/3); facts incl. 3,283 params,
6,000 attempts, 4,800/1,200 split; class rows Fail 98.74/99.49/99.12/395, Average
98.73/97.99/98.36/398, Top 99.26/99.26/99.26/407 + macro/weighted rows 98.91%/98.92%;
9 confusion cells (3 diagonal, 2 zero, first 393 = 99.5% of row); ablation bars 89.2% /
61.7% / 61.7% matching formula and "2.75 pts lower"; model rows LR 98.58%, RF 98.83%, NN
selected/LIVE 98.92% with CV 98.80% ± 0.42%; 7 features; UCI 86.12%/84.32% and OULAD
88.25%/80.43%. At 390px class table fits 318px (scrollWidth 318), confusion/benchmark/
feature cards fit, model table scrolls (598px) with visible hint; topbar shows Desk,
History, Model and fits. Screenshots `02b-model-report.png`, `14b-mobile-model.png`,
`model-desktop*.png`, `model-mobile*.png` reviewed visually.

Fixes made during frontend verification: removed unused `ClassBadge` import in
`ResultPage`; `ConfirmDialog` busy state keeps `confirmLabel` + spinner; `format.ts` readout
order (Score, Weighted score, Easy/Medium/Hard accuracy, Missed easy questions, Avg time
per question); `UploadTray` hoisted helpers, removed eslint-disable comment, `.tray-card`
focus/scroll fix; `attemptReducer` default branch; `ToastContext` import
`../components/Icons`; `types.ts` added `ErrorEnvelope`; removed unused `hasFilters`;
`.not-found` CSS; login hero sizing (`max-width: 16ch`, no mobile `.auth__art-copy`
max-width); `.past-row .class-badge { justify-self: start; }`; hide keyboard hint at
<=640px; E2E assertions use `textContent` for CSS-uppercased text and check
`document.fonts` loaded before font test.

Gotcha: `start-services.ps1` bash call appeared to time out with `ChildProcess.kill`
because child processes held handles, but services started fine — verify via ports
8000/8080/5173 and `pids.json`. The Playwright harness and screenshots are NOT in the
repo (temp only). `frontend/node_modules` and `frontend/dist` are gitignored; `dist/` was
rebuilt after the final CSS edits. Extra temp helpers `check-h1.mjs`, `check-login.mjs`,
`debug-fonts.mjs`, and `model-check.mjs` also live in the temp E2E folder.

## 6. Verification log (all passed)
- React frontend (2026-12-27): `npm run typecheck` + `npm run build` from `frontend/` with
  portable Node -> **passed** after adding the model report (64 modules; lazy page chunks +
  bundled fonts; dist main JS 279.89 kB / 89.31 kB gzip, ModelPage chunk 18.31 kB / 5.10 kB
  gzip). Details in section 5c.
- Model report focused browser check (2026-12-27): `model-check.mjs` -> `MODEL_CHECK_OK`
  on desktop 1440x980 and mobile 390x844; exact metric/section/table/benchmark assertions,
  no page/element overflow, class table fits at 390px, comparison table scrolls with hint,
  screenshots visually reviewed. See section 5c.
- Live full-stack browser E2E (2026-12-27): uvicorn FastAPI + packaged Spring jar (in-memory
  H2) + Vite dev server, driven by Playwright/Edge -> `E2E_OK` / `ALL CHECKS PASSED`
  (register/login, dashboard model-report link, desktop + mobile model report, upload, quiz
  overview, attempt timer/shortcuts/answer sheet, leave/submit dialogs, result + review
  filters + fresh-tab reload, history search/filters, expected 404 error states, mobile
  390x844 all pages, auth persistence). Services stopped afterwards; harness temp only
  (section 5c).
- Spring Boot backend (2026-12-27): `.\mvnw.cmd test` from `backend/` -> **10 passed** (8 MockMvc
  integration + 2 JSON contract); packaged jar smoke-tested against live uvicorn/FastAPI with API
  key -> `SMOKE_OK` (details in section 5b).
- Pytest suite: **31 passed** (`python -m pytest -q` from `python-ai/`; ~20 s).
  Covers loader (MD/TXT/PDF/DOCX/slide deck/errors), pipeline equivalence vs saved artifacts,
   fallback mix, seed determinism/variation, single-doc 3/4/3, service health + expanded
   `/model/info` (per-class report, confusion matrices, class counts, real benchmarks),
  uploads + leakage checks, upload errors incl. early 413 via monkeypatched `MAX_FILE_BYTES`,
  attempts Top/Average/Fail/unanswered with exact features (score 50.0, weighted 0.35,
  easy 1.0, medium 0.5, hard 0.0, avg 32.9 -> Average), validation errors, 404, simulated
  500, model-not-loaded 503, API key 401/200.
- Step 1-3 re-run after latest edits: `chunks.csv`, `question_bank.csv`, `cluster_summary.csv`,
  `k_selection.csv`, `questions.csv`, `quiz.json` all md5-identical; `attempts.csv` and
  `classifier_metrics.json` untouched.
- Ad-hoc PyMuPDF 7-slide deck smoke test (temp file only): 200, 10 qs, 3/4/3.
- Step 7 OULAD benchmark run: metrics saved to `data/oulad/oulad_classifier_metrics.json`.
- Step 8 charts: 9 PNGs generated in `python-ai/charts/` (class distribution, model
  comparison, CV, 3-model confusion heatmaps, NN per-class, ablation, UCI CM, OULAD
  results, OULAD CM); all visually inspected; `REPORT.md` section 7 embeds them.
  `data/` and `models/` were not modified.

## 7. Key design decisions / rules
- Spring Boot is the **single source of truth** (users/auth, stored quizzes, answer keys,
  attempts, results). Python FastAPI is **stateless** (except loaded model).
- Frontend must **never** receive `answer_index`, `answer`, `source_text`.
- Spring sends grading payloads (difficulty, correct_index per question) to `/attempts`; the
  browser never sees them.
- Spring computes `time_sec` server-side: `startedAt` when the attempt starts, `receivedAt` when
  submitted, elapsed split evenly across the quiz questions (capped at 3600 s/question). Browser
  times are never accepted. Implemented in `AttemptService`. Review answers (`correct_index`,
  `answer`, `source_text`) are returned only in the submit/get-result responses after submission.
- Only **K-Means** (topic grouping) + **Neural Network** (grade prediction) run in the app;
  LR/RF are report baselines.
- Python service is called server-to-server by Spring; protect with `SERVICE_API_KEY` +
  bind to 127.0.0.1 (header not required when env var empty, e.g. local dev/tests).
- Report must always state the headline 98.9% is on simulated labels and show real
  benchmarks (UCI 86.1%, OULAD 88.2% RF) honestly.
- Frontend is a client-side-routed SPA (React 19 + Vite 8 + TypeScript 7), branded
  "Quizbench" (navy blueprint sidebar, drafting-paper bg, ultramarine + signal orange,
  Bricolage/Instrument/JetBrains fonts bundled). Backend URL comes from
  `VITE_API_BASE_URL` (default `http://localhost:8080`).
- Frontend never sees or stores quiz answer keys; it only sends `{questionId,
  selectedIndex}` on submit. Official timing stays server-side; the browser timer is
  display-only. In-progress answers are kept in sessionStorage and restored on reload.
- Auth: JWT in localStorage `quizbench.auth.v1`; no refresh token (re-login after expiry,
  default 720 min). 401 clears the session. Friendly error mapping lives in `lib/api.ts`.
- Retake = upload the same document again with a different optional seed (empty = 42).

## 8. Next steps
1. Full stack is built and verified. Ask the user to try the app: start FastAPI (:8000),
   backend (:8080), and frontend (:5173) with the same `SERVICE_API_KEY`; register, upload
   a document, take the quiz, review the result, history, and Model report. No known bugs
   are open.
2. Optional polish/deployment if requested: copy the temp Playwright E2E harness into the
   repo, switch H2 file DB to MySQL/Postgres via datasource env vars, add rate limiting /
   refresh tokens / delete-quiz endpoint, deploy `frontend/dist` with SPA fallback and add
   the deployed origin to `APP_CORS_ALLOWED_ORIGINS`.
3. Open questions for user: keep H2 or move to MySQL/Postgres; make a git commit (repo
   still has no commits); any visual/copy tweaks after they try the app.

## 9. Useful commands (run from `python-ai/`)
```
python step1_chunk_documents.py
python step2_cluster_questions.py
python step3_generate_quiz.py
python step4_simulate_attempts.py
python step5_train_classifier.py
python step6_train_real_classifier.py
python step7_train_oulad_classifier.py
python step8_make_charts.py
python -m pytest
uvicorn service.main:app --host 127.0.0.1 --port 8000
```
Set an API key in PowerShell before running uvicorn (use the same value for the backend):
```
$env:SERVICE_API_KEY="choose-a-secret"
```
Backend (run from `backend/`):
```
.\mvnw.cmd test
.\mvnw.cmd spring-boot:run
```
Frontend (run from `frontend/`, after adding portable Node to PATH):
```
$env:Path = "C:\Users\BILAL\Desktop\ML Final lab\.tools\node-v26.15.1-win-x64;$env:Path"
npm run dev
npm run typecheck
npm run build
npm run preview
```
Note: re-running step scripts regenerates data deterministically (seeds = 42).

## 10. Review & improvement suggestions (implemented 2026-12-23)

All high/medium items from the earlier review were implemented and verified:
1. **Quiz mix fixed.** `_fallback_select` in step3 + `_balance_difficulties` fallback in
   `service/quiz_pipeline.py`; sample-doc artifacts unchanged; single docs 02-05 give exact
   3/4/3, slide deck 3/4/3. Limitation: 01_intro has only 9 valid questions -> 9 qs.
2. **pytest suite added** (`python-ai/tests/`, pytest pinned); 31 tests pass.
3. **Report evidence added.** Stratified 5-fold CV, confusion matrices, per-class report, and
   ablation are in `data/classifier_metrics.json` and written up in `REPORT.md`, with the
   honest note that simulated labels explain the ~99% score and real UCI gives 86.1%.
4. **Integrity hardening.** API-key header on upload/attempts/predict (`SERVICE_API_KEY`),
   bind to 127.0.0.1 in docs, Spring-side `time_sec` rule recorded (implemented later in Spring; see 5b).
5. **Dependencies/docs/git.** `requirements.txt` pinned (+ pytest); `README.md`,
   `.gitignore` added; git repo initialized (no commit unless user asks).
6. **Question quality.** Noun/technical-term POS filter with offline fallback; trivial blanks
   rejected; retake `seed` param added; distractor rules unchanged.
7. **Upload robustness.** Early `UploadFile.size` 413 check; long first-line title fallback
   (100 chars / 16 words); blank-line paragraphs + bullet stripping + PDF page breaks;
   slide-deck PDF test added.
8. **`GET /model/info`** added (architecture, parameter count, metrics, CV, ablation); later
   expanded (2026-12-27) with `model_file`, `classes`, `class_counts`, per-model
   `labels`/`confusion_matrix`/`report`, and `real_benchmarks`, plus the `/model` report page.
9. **OULAD benchmark** (`step7_train_oulad_classifier.py`): LR 84.8%, RF 88.2% accuracy
   (macro F1 0.80); saved metrics JSON; benchmark/discussion only (not loaded by app).

Known remaining limitations / optional follow-ups:
- NLTK tagger data could not be downloaded here (GitHub blocked); heuristic fallback is used.
- No hard cap on pages/chunks for huge documents (only the 10 MB byte limit).
- 01_intro module gives 9 questions (not 10) because only 9 candidate sentences survive.
- Server-side timing (`time_sec`) is implemented in the Spring backend (`AttemptService`).
- Frontend: browser E2E harness + screenshots live only in the temp folder (not committed);
  no CI; JWT is stored in localStorage with no refresh token; production hosting/SPA
  fallback config is not in the repo yet.
- No commit has been made yet; ask the user if they want one.

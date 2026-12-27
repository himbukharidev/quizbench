# Quizbench - Spring Boot Backend

REST backend for the study platform. It is the single source of truth for users,
uploaded quizzes (including secret answer keys), attempts, and results. It calls the
stateless Python FastAPI AI service server-to-server.

- Java 23, Spring Boot 3.5.16, Spring Security (JWT), Spring Data JPA, H2 (file DB)
- Maven wrapper included (`mvnw` / `mvnw.cmd`); no system Maven needed
- Tests: 10 passing (8 MockMvc integration tests + 2 JSON contract tests)

## Run

1. Start the AI service first (from `python-ai/`):

```
$env:SERVICE_API_KEY="choose-a-secret"
uvicorn service.main:app --host 127.0.0.1 --port 8000
```

2. Start the backend (from `backend/`):

```
$env:SERVICE_API_KEY="choose-a-secret"
.\mvnw.cmd spring-boot:run
```

The backend listens on `http://localhost:8080`. The H2 database file is created at
`backend/data/ml-lab.mv.db` (delete that folder to reset all data). When run from an IDE,
set the working directory to `backend/` and add the env vars there.

If `SERVICE_API_KEY` is empty/unset, the AI service runs without an API key and the
backend sends no `X-API-Key` header (local dev only).

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `SERVER_PORT` | `8080` | Backend port |
| `AI_SERVICE_BASE_URL` | `http://127.0.0.1:8000` | FastAPI base URL |
| `SERVICE_API_KEY` | empty | Sent as `X-API-Key` to FastAPI when non-empty |
| `APP_JWT_SECRET` | dev-only default | HS256 secret, must be >= 32 bytes; override in real use |
| `APP_JWT_EXPIRATION_MINUTES` | `720` | JWT lifetime |
| `APP_CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173` | Comma-separated CORS origins |

Spring datasource can be overridden with standard `SPRING_DATASOURCE_URL` etc.

## Endpoints

Everything returns JSON. Protected endpoints need `Authorization: Bearer <token>`.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register` | no | Create account -> JWT + user |
| POST | `/api/auth/login` | no | Login -> JWT + user |
| GET | `/api/auth/me` | yes | Current user |
| POST | `/api/documents/quiz?seed=N` | yes | Upload PDF/DOCX/MD/TXT (multipart `file`, max 10 MB) -> saved quiz, **no answers** |
| GET | `/api/quizzes` | yes | Own quiz history |
| GET | `/api/quizzes/{quizId}` | yes | Public quiz (questions + options only) |
| POST | `/api/quizzes/{quizId}/attempts` | yes | Start an attempt -> `attemptId`, `startedAt` (server time), public questions |
| POST | `/api/attempts/{attemptId}/submit` | yes | Submit `{ "answers": [{ "questionId": "Q07", "selectedIndex": 1 }] }` -> graded result |
| GET | `/api/attempts/{attemptId}` | yes | Saved result after submission (includes review answers) |
| GET | `/api/attempts?quizId=` | yes | Attempt history (submitted only), optional quiz filter |
| GET | `/api/system/health` | no | Backend + AI service health |
| GET | `/api/system/model-info` | no | Proxied FastAPI `/model/info` |

Request/response details:

- Register: `{"username":"alice","password":"password123","displayName":"Alice"}`;
  username 3-30 chars `[A-Za-z0-9_.-]`, password 8-100 chars; username is stored lowercase.
- Quiz upload response: `{id, documentId, title, questionCount, difficultyMix:{hard,medium,easy},
  createdAt, questions:[{questionId,difficulty,question,options}]}`.
- Public questions never contain `correctIndex`, `answer`, `answerKey`, `sourceText`.
- Submit answers: `selectedIndex` is `0..3` or `null` (unanswered). Omitted questions count as
  unanswered. Unknown/duplicate `questionId`s and out-of-range indexes are rejected with 422.
- Result: `{attemptId, quizId, quizTitle, totalQuestions, correctCount, wrongCount, scorePct,
  weightedScore, avgTimeSec, features, predictedClass, probabilities, durationSec, startedAt,
  submittedAt, results:[{questionId, difficulty, question, options, correct, correctIndex,
  selectedIndex, answer, sourceText}]}`. Review answers are only returned after submission.
- `time_sec` is computed **server-side**: total elapsed between `startedAt` (start attempt)
  and submit receipt, split evenly across the quiz questions (capped at 3600 s). Client times
  are never accepted.

## Error shape

Same shape as the FastAPI service:

```json
{"error": {"code": "...", "message": "...", "path": "/...", "timestamp": "ISO-UTC", "details": [...]}}
```

| Case | Status | Code |
|---|---|---|
| Validation / bad JSON / unknown or duplicate question | 422 | `validation_error` (+ `details`) |
| Missing/invalid JWT | 401 | `unauthorized` |
| Invalid login | 401 | `invalid_credentials` |
| Duplicate username | 409 | `username_taken` |
| Other user's quiz/attempt (hidden) | 404 | `quiz_not_found` / `attempt_not_found` |
| Attempt already submitted | 409 | `attempt_already_submitted` |
| Result requested before submit | 409 | `attempt_in_progress` |
| Empty upload | 422 | `invalid_document` |
| File > 10 MB | 413 | `file_too_large` |
| FastAPI document errors | forwarded | `unsupported_file_type`, `invalid_document`, `document_too_short`, `quiz_generation_failed`, ... |
| FastAPI model not loaded | 503 | `model_not_loaded` |
| FastAPI unreachable | 503 | `ai_service_unavailable` |
| FastAPI rejected backend API key | 502 | `ai_service_auth_error` |
| FastAPI invalid response / 5xx | 502 (or forwarded 5xx) | `ai_service_error` / forwarded |
| Unknown route | 404 | `http_error` |
| Unhandled error | 500 | `internal_server_error` |

## Project layout

```
backend/
  pom.xml, mvnw, mvnw.cmd, .mvn/
  src/main/java/com/mllab/backend/
    BackendApplication.java
    config/       AppConfig (Clock), AiClientConfig (RestClient), SecurityConfig (JWT/CORS)
    domain/       User, Document, Quiz, Question, AnswerKey, Attempt, AttemptResult, AttemptStatus
    repository/   Spring Data JPA repositories
    dto/          auth, quiz, attempt, ai, error DTO records
    client/       AiServiceClient + AiServiceException (FastAPI HTTP client)
    security/     AuthPrincipal, JwtService, JwtAuthenticationFilter
    exception/    ApiException, GlobalExceptionHandler
    service/      AuthService, QuizService, AttemptService
    web/          AuthController, QuizController, AttemptController, SystemController
  src/main/resources/application.yml
  src/test/java/com/mllab/backend/
    BackendApiIntegrationTest, AiDtosJsonTest, MutableClock, TestClockConfig
  src/test/resources/application.yml
```

## Tests

From `backend/`:

```
.\mvnw.cmd test
```

Covers auth (register/login/me/JWT errors), quiz upload + answer-key storage + no leakage,
AI error mapping, server-side timing and grading payload built from stored keys, retake
isolation, validation, retryable AI failure, history, system endpoints, and snake_case JSON
contracts with FastAPI.

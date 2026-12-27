"""FastAPI service for the learning platform.

Run from python-ai/:
    uvicorn service.main:app --port 8000

Endpoints:
    GET  /health          -> service + model status
    GET  /model/info      -> architecture, features, full test metrics (per-class reports,
                             confusion matrices), CV, ablation
    GET  /career/options  -> career profile options (O*NET skills, abilities, interests, ...)
    POST /career/recommend -> career profile -> top-5 O*NET occupations with match scores
    POST /documents/quiz  -> upload PDF/DOCX/MD/TXT (+ optional ?seed=N) -> quiz + answer key
    POST /attempts        -> submitted answers -> score, 7 features, Top/Average/Fail
    POST /predict         -> 7 attempt features -> Top/Average/Fail + probabilities

Security / integrity:
    - Set env var SERVICE_API_KEY to require the `X-API-Key` header on
      /documents/quiz, /career/options, /career/recommend, /attempts and /predict
      (Spring sends it). When unset, endpoints are open for local development;
      keep uvicorn on 127.0.0.1.
    - `/documents/quiz` is server-to-server: Spring must store `answer_key`
      and never send it to the browser.
    - `time_sec` must be computed by the Spring backend from served_at /
      received_at timestamps, never taken from the browser.
All errors are caught by global exception handlers and returned in one shape:
    {"error": {"code", "message", "path", "timestamp", "details"?}}
"""
from __future__ import annotations

import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import joblib
import pandas as pd
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from .attempts import grade_answers
from .career import CareerState
from .document_loader import MAX_FILE_BYTES, load_document
from .errors import (
    CareerModelNotLoadedError,
    CareerPredictionError,
    CareerValidationError,
    DocumentError,
    ModelNotLoadedError,
    PredictionError,
)
from .quiz_pipeline import generate_quiz

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("student_model_service")

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "student_classifier.joblib"
METRICS_PATH = ROOT / "data" / "classifier_metrics.json"
SERVICE_API_KEY = os.getenv("SERVICE_API_KEY", "").strip()
MODEL_NOT_LOADED_MESSAGE = (
    "The prediction model is not loaded. "
    "Train it with step5_train_classifier.py first."
)


class AttemptFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score_pct: float = Field(ge=0, le=100, description="Overall quiz score (%)")
    weighted_score: float = Field(ge=0, le=1, description="Difficulty-weighted score")
    easy_accuracy: float = Field(ge=0, le=1, description="Accuracy on easy questions")
    medium_accuracy: float = Field(ge=0, le=1, description="Accuracy on medium questions")
    hard_accuracy: float = Field(ge=0, le=1, description="Accuracy on hard questions")
    missed_easy: int = Field(ge=0, le=10, description="Easy questions answered wrong")
    avg_time_sec: float = Field(gt=0, le=3600, description="Average seconds per question")


class PredictionResponse(BaseModel):
    label: str
    probabilities: dict[str, float]


class CareerProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    interests: list[str] = Field(default_factory=list, max_length=6)
    skills: list[str] = Field(default_factory=list, max_length=35)
    abilities: list[str] = Field(default_factory=list, max_length=52)
    subjects: list[str] = Field(default_factory=list, max_length=8)
    tech_areas: list[str] = Field(default_factory=list, max_length=9)
    software_tools: list[str] = Field(default_factory=list, max_length=77)


class QuizQuestion(BaseModel):
    question_id: str
    difficulty: str
    question: str
    options: list[str]


class AnswerKeyItem(BaseModel):
    correct_index: int
    answer: str
    source_text: str


class QuizResponse(BaseModel):
    document_id: str
    title: str
    question_count: int
    difficulty_mix: dict[str, int]
    questions: list[QuizQuestion]
    answer_key: dict[str, AnswerKeyItem]


class AnswerItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1, max_length=50)
    difficulty: Literal["easy", "medium", "hard"]
    correct_index: int = Field(ge=0, le=3)
    selected_index: int | None = Field(default=None, ge=0, le=3)
    time_sec: float = Field(ge=0, le=3600)


class AttemptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[AnswerItem] = Field(min_length=1, max_length=50)


class QuestionResult(BaseModel):
    question_id: str
    correct: bool
    correct_index: int
    selected_index: int | None = None


class AttemptResponse(BaseModel):
    total_questions: int
    correct_count: int
    wrong_count: int
    score_pct: float
    weighted_score: float
    avg_time_sec: float
    features: dict[str, float | int]
    predicted_class: str
    probabilities: dict[str, float]
    results: list[QuestionResult]


class ModelState:
    def __init__(self) -> None:
        self.bundle: dict[str, Any] | None = None
        self.load_error: str | None = None

    @property
    def loaded(self) -> bool:
        return self.bundle is not None

    def load(self) -> None:
        try:
            bundle = joblib.load(MODEL_PATH)
            if not {"features", "classes", "model"} <= set(bundle):
                raise ValueError("model file is missing required keys")
            self.bundle = bundle
            self.load_error = None
            logger.info(
                "Loaded model '%s' from %s",
                bundle.get("model_name", "unknown"),
                MODEL_PATH,
            )
        except Exception as exc:
            self.bundle = None
            self.load_error = str(exc)
            logger.exception("Failed to load model from %s", MODEL_PATH)

    def predict(self, payload: dict[str, Any]) -> tuple[str, dict[str, float]]:
        if self.bundle is None:
            raise ModelNotLoadedError(MODEL_NOT_LOADED_MESSAGE)
        feature_names = self.bundle["features"]
        model = self.bundle["model"]
        row = pd.DataFrame([{name: payload[name] for name in feature_names}])
        probabilities = model.predict_proba(row)[0]
        classes = [str(label) for label in model.classes_]
        predicted = classes[int(probabilities.argmax())]
        prob_map = {
            label: round(float(probability), 4)
            for label, probability in zip(classes, probabilities)
        }
        return predicted, prob_map


model_state = ModelState()
career_state = CareerState()


def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """Require `X-API-Key` when SERVICE_API_KEY is configured (open in local dev)."""
    if not SERVICE_API_KEY:
        return
    if x_api_key is None or not secrets.compare_digest(x_api_key, SERVICE_API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    model_state.load()
    career_state.load()
    yield


app = FastAPI(
    title="Student Performance Prediction Service",
    version="2.0.0",
    lifespan=lifespan,
)


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    body: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "path": request.url.path,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    }
    if details:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


@app.exception_handler(ModelNotLoadedError)
async def handle_model_not_loaded(
    request: Request, exc: ModelNotLoadedError
) -> JSONResponse:
    logger.error("Model unavailable on %s %s: %s", request.method, request.url.path, exc)
    return error_response(request, 503, "model_not_loaded", str(exc))


@app.exception_handler(PredictionError)
async def handle_prediction_error(
    request: Request, exc: PredictionError
) -> JSONResponse:
    logger.error("Prediction failed on %s %s: %s", request.method, request.url.path, exc)
    return error_response(
        request, 500, "prediction_failed", "The model could not make a prediction."
    )


@app.exception_handler(DocumentError)
async def handle_document_error(request: Request, exc: DocumentError) -> JSONResponse:
    logger.warning("Document rejected on %s %s: %s", request.method, request.url.path, exc)
    return error_response(request, exc.status_code, exc.code, str(exc))


@app.exception_handler(CareerModelNotLoadedError)
async def handle_career_model_not_loaded(
    request: Request, exc: CareerModelNotLoadedError
) -> JSONResponse:
    logger.error("Career model unavailable on %s %s: %s", request.method, request.url.path, exc)
    return error_response(request, 503, "career_model_not_loaded", str(exc))


@app.exception_handler(CareerValidationError)
async def handle_career_validation_error(
    request: Request, exc: CareerValidationError
) -> JSONResponse:
    logger.warning("Career profile rejected on %s %s: %s", request.method, request.url.path, exc)
    return error_response(
        request, 422, "validation_error", str(exc), exc.details or None
    )


@app.exception_handler(CareerPredictionError)
async def handle_career_prediction_error(
    request: Request, exc: CareerPredictionError
) -> JSONResponse:
    logger.error("Career prediction failed on %s %s: %s", request.method, request.url.path, exc)
    return error_response(
        request,
        500,
        "career_prediction_failed",
        "The career model could not score this profile.",
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        {
            "field": ".".join(str(part) for part in error["loc"] if part != "body"),
            "message": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]
    return error_response(
        request, 422, "validation_error", "Invalid request data.", details
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    return error_response(request, exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return error_response(
        request, 500, "internal_server_error", "An unexpected error occurred."
    )


def _run_prediction(features: dict[str, Any]) -> tuple[str, dict[str, float]]:
    try:
        return model_state.predict(features)
    except ModelNotLoadedError:
        raise
    except Exception as exc:
        raise PredictionError(str(exc)) from exc


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok" if model_state.loaded else "degraded",
        "model_loaded": model_state.loaded,
        "model_name": model_state.bundle.get("model_name") if model_state.loaded else None,
        "career_model_loaded": career_state.loaded,
        "features": model_state.bundle.get("features", []) if model_state.loaded else [],
    }


def _read_metrics_file(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Could not read metrics file %s", path)
        return None


@lru_cache(maxsize=1)
def _load_metrics() -> dict[str, Any] | None:
    return _read_metrics_file(METRICS_PATH)


@app.get("/model/info")
def model_info() -> dict[str, Any]:
    """Model architecture, features and saved evaluation metrics."""
    metrics = _load_metrics()
    bundle = model_state.bundle or {}
    features = bundle.get("features", [])
    architecture = dict(metrics.get("neural_network_architecture") or {}) if metrics else {}
    if architecture:
        architecture["input_units"] = len(features)

    parameter_count: int | None = None
    model = bundle.get("model")
    if model is not None:
        estimator = model.named_steps.get("model", model) if hasattr(model, "named_steps") else model
        if hasattr(estimator, "coefs_") and hasattr(estimator, "intercepts_"):
            parameter_count = int(
                sum(array.size for array in estimator.coefs_)
                + sum(array.size for array in estimator.intercepts_)
            )

    test_metrics = None
    if metrics:
        test_metrics = {
            "selected_model": metrics.get("selected_model"),
            "results": {
                name: {
                    "accuracy": result.get("accuracy"),
                    "macro_f1": result.get("macro_f1"),
                    "labels": result.get("labels"),
                    "confusion_matrix": result.get("confusion_matrix"),
                    "report": result.get("report"),
                }
                for name, result in (metrics.get("results") or {}).items()
            },
        }

    return {
        "model_loaded": model_state.loaded,
        "model_name": bundle.get("model_name"),
        "model_file": MODEL_PATH.relative_to(ROOT).as_posix(),
        "features": features,
        "classes": bundle.get("classes", []),
        "hidden_layers": bundle.get("hidden_layers"),
        "architecture": architecture or None,
        "parameter_count": parameter_count,
        "training": metrics.get("dataset") if metrics else None,
        "class_counts": metrics.get("class_counts") if metrics else None,
        "test_metrics": test_metrics,
        "cross_validation": metrics.get("cross_validation") if metrics else None,
        "ablation": metrics.get("ablation") if metrics else None,
    }


@app.post(
    "/documents/quiz",
    response_model=QuizResponse,
    dependencies=[Depends(require_api_key)],
)
async def create_quiz(
    file: UploadFile = File(
        ..., description="Study document (.pdf, .docx, .md, .txt)"
    ),
    seed: int | None = Query(
        default=None,
        ge=0,
        le=2147483647,
        description="Optional seed: different seeds give different distractors and option order.",
    ),
) -> QuizResponse:
    """Upload a study document and get a generated quiz (server-to-server)."""
    if file.size is not None and file.size > MAX_FILE_BYTES:
        raise DocumentError(
            "The uploaded file is too large (maximum 10 MB).",
            status_code=413,
            code="file_too_large",
        )
    data = await file.read()
    filename = file.filename or "document"
    title, paragraphs = await run_in_threadpool(load_document, filename, data)
    payload = await run_in_threadpool(generate_quiz, title, paragraphs, seed)
    logger.info(
        "Generated quiz '%s': %d questions from %s",
        payload["title"],
        payload["question_count"],
        filename,
    )
    return QuizResponse(**payload)


@app.post(
    "/attempts",
    response_model=AttemptResponse,
    dependencies=[Depends(require_api_key)],
)
def submit_attempt(attempt: AttemptRequest) -> AttemptResponse:
    """Grade submitted answers, build the 7 features and predict the class."""
    features, results, correct_count, wrong_count = grade_answers(
        [answer.model_dump() for answer in attempt.answers]
    )
    label, probabilities = _run_prediction(features)
    return AttemptResponse(
        total_questions=len(attempt.answers),
        correct_count=correct_count,
        wrong_count=wrong_count,
        score_pct=features["score_pct"],
        weighted_score=features["weighted_score"],
        avg_time_sec=features["avg_time_sec"],
        features=features,
        predicted_class=label,
        probabilities=probabilities,
        results=results,
    )


@app.post(
    "/predict",
    response_model=PredictionResponse,
    dependencies=[Depends(require_api_key)],
)
def predict(attempt: AttemptFeatures) -> PredictionResponse:
    label, probabilities = _run_prediction(attempt.model_dump())
    return PredictionResponse(label=label, probabilities=probabilities)


@app.get("/career/options", dependencies=[Depends(require_api_key)])
def career_options() -> dict[str, Any]:
    """Profile options and grouped O*NET features for the career recommender."""
    return career_state.options()


@app.post("/career/recommend", dependencies=[Depends(require_api_key)])
def recommend_career(profile: CareerProfileRequest) -> dict[str, Any]:
    """Score a student career profile and return the top-5 matching occupations."""
    try:
        return career_state.recommend(profile.model_dump())
    except (CareerModelNotLoadedError, CareerValidationError, CareerPredictionError):
        raise
    except Exception as exc:
        raise CareerPredictionError(str(exc)) from exc

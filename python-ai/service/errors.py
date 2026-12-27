"""Service-level exceptions mapped to HTTP error responses by the global handlers."""
from __future__ import annotations


class ModelNotLoadedError(Exception):
    """The trained model file is missing or could not be loaded."""


class PredictionError(Exception):
    """The model failed while producing a prediction."""


class DocumentError(Exception):
    """An uploaded document could not be converted into quiz questions."""

    def __init__(
        self, message: str, *, status_code: int = 422, code: str = "document_error"
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class CareerDatasetError(Exception):
    """The O*NET source data is missing or cannot be preprocessed."""


class CareerModelNotLoadedError(Exception):
    """The trained career recommender artifact is missing or invalid."""


class CareerValidationError(Exception):
    """A career profile contains unknown or incomplete selections."""

    def __init__(self, message: str, details: list[dict[str, str]] | None = None) -> None:
        super().__init__(message)
        self.details = details or []


class CareerPredictionError(Exception):
    """The career model failed while scoring a profile."""

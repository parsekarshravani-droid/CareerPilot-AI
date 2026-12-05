"""Parse a JSON request body with a Pydantic model, returning ApiError details."""

from __future__ import annotations

from flask import request
from pydantic import ValidationError

from ..utils.errors import ApiError
from .pydantic_models import validation_errors


def parse_body(model_cls):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError("Request body must be a JSON object", 400)
    try:
        return model_cls.model_validate(payload)
    except ValidationError as exc:
        raise ApiError("Validation failed", 422, validation_errors(exc)) from exc

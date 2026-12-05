"""Uniform JSON error responses."""

from __future__ import annotations

import logging

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Raised inside services/routes for expected, user-facing failures."""

    def __init__(self, message: str, status: int = 400, details=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.details = details

    def to_dict(self) -> dict:
        payload = {"error": self.message}
        if self.details is not None:
            payload["details"] = self.details
        return payload


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        return jsonify(err.to_dict()), err.status

    @app.errorhandler(404)
    def handle_404(_err):
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(405)
    def handle_405(_err):
        return jsonify({"error": "Method not allowed"}), 405

    @app.errorhandler(413)
    def handle_413(_err):
        return jsonify({"error": "Uploaded file is too large"}), 413

    @app.errorhandler(HTTPException)
    def handle_http(err: HTTPException):
        return jsonify({"error": err.description}), err.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        # Log the stack trace server-side, but never leak internals to clients.
        logger.exception("Unhandled error: %s", err)
        return jsonify({"error": "Something went wrong. Please try again."}), 500

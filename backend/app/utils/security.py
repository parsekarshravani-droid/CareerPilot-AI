"""Password hashing, signed auth tokens and the ``auth_required`` decorator.

Tokens are signed with ``itsdangerous`` (HMAC + timestamp) and expire after
``AUTH_TOKEN_TTL_HOURS``. Passwords use Werkzeug's PBKDF2 implementation.
"""

from __future__ import annotations

from functools import wraps

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from ..models import User


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256:600000")


def verify_password(password: str, password_hash: str) -> bool:
    return check_password_hash(password_hash, password)


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"], salt=current_app.config["AUTH_TOKEN_SALT"]
    )


def create_access_token(user_id: int) -> str:
    return _serializer().dumps({"uid": user_id})


def decode_access_token(token: str) -> int | None:
    max_age = current_app.config["AUTH_TOKEN_TTL_HOURS"] * 3600
    try:
        payload = _serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None
    user_id = payload.get("uid")
    return int(user_id) if user_id is not None else None


def _bearer_token() -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header.split(" ", 1)[1].strip()
    # Fallback for EventSource / download links that cannot set headers.
    return request.args.get("token")


def auth_required(view):
    """Reject unauthenticated requests with 401 and expose ``g.current_user``."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        token = _bearer_token()
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        user_id = decode_access_token(token)
        if user_id is None:
            return jsonify({"error": "Invalid or expired token"}), 401
        user = User.query.get(user_id)
        if user is None:
            return jsonify({"error": "User no longer exists"}), 401
        g.current_user = user
        return view(*args, **kwargs)

    return wrapper


def owns(user_id: int) -> bool:
    """Authorization helper: does the active user own this row?"""
    return bool(g.current_user and g.current_user.id == user_id)

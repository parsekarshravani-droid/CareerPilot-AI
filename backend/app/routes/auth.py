"""Authentication routes."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ..schemas.pydantic_models import LoginInput, ProfileUpdateInput, RegisterInput
from ..schemas.validation import parse_body
from ..services import auth_service
from ..utils.errors import ApiError
from ..utils.rate_limit import rate_limit
from ..utils.security import auth_required, verify_password
from ..utils.storage import user_storage_dir

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.post("/register")
@rate_limit(limit=10, window=300)
def register():
    payload = parse_body(RegisterInput)
    user, token = auth_service.register(
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        target_role=payload.target_role,
    )
    return jsonify({"user": user.to_dict(), "token": token}), 201


@bp.post("/login")
@rate_limit(limit=15, window=300)
def login():
    payload = parse_body(LoginInput)
    user, token = auth_service.login(payload.email, payload.password)
    return jsonify({"user": user.to_dict(), "token": token})


@bp.post("/logout")
def logout():
    # Tokens are stateless; the client discards its copy. Documented in README.
    return jsonify({"message": "Signed out. Discard the token on the client."})


@bp.get("/me")
@auth_required
def me():
    user = g.current_user
    return jsonify(
        {
            "user": user.to_dict(),
            "skills": auth_service.user_skills(user.id),
        }
    )


@bp.patch("/profile")
@auth_required
def update_profile():
    payload = parse_body(ProfileUpdateInput)
    user = auth_service.update_profile(g.current_user, payload.model_dump(exclude_unset=True))
    return jsonify({"user": user.to_dict()})


@bp.post("/password")
@auth_required
def change_password():
    body = request.get_json(silent=True) or {}
    current = str(body.get("current_password", ""))
    new = str(body.get("new_password", ""))
    if not current or not new:
        raise ApiError("current_password and new_password are required", 422)
    auth_service.change_password(g.current_user, current, new)
    return jsonify({"message": "Password updated"})


@bp.delete("/account")
@auth_required
def delete_account():
    body = request.get_json(silent=True) or {}
    if body.get("confirm") != "DELETE":
        raise ApiError('Send {"confirm": "DELETE"} to permanently delete your account', 428)
    if not verify_password(str(body.get("password", "")), g.current_user.password_hash):
        raise ApiError("Password is incorrect", 401)
    user_id = g.current_user.id
    auth_service.delete_account(g.current_user)
    # Remove any empty private storage directory.
    try:
        path = user_storage_dir(user_id)
        path.rmdir()
    except OSError:
        pass
    return jsonify({"message": "Account and all career data deleted"})

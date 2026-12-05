"""Authentication and account lifecycle."""

from __future__ import annotations

from ..extensions import db
from ..models import Resume, User
from ..utils.errors import ApiError
from ..utils.security import create_access_token, hash_password, verify_password
from ..utils.storage import delete_file


def register(email: str, password: str, full_name: str, target_role: str | None = None) -> tuple[User, str]:
    existing = User.query.filter_by(email=email.lower()).first()
    if existing:
        raise ApiError("An account with this email already exists", 409)

    user = User(
        email=email.lower().strip(),
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        target_role=(target_role or "").strip() or None,
    )
    db.session.add(user)
    db.session.commit()
    return user, create_access_token(user.id)


def login(email: str, password: str) -> tuple[User, str]:
    user = User.query.filter_by(email=email.lower().strip()).first()
    # Same message for unknown email and wrong password (no account enumeration).
    if user is None or not verify_password(password, user.password_hash):
        raise ApiError("Invalid email or password", 401)
    return user, create_access_token(user.id)


def update_profile(user: User, changes: dict) -> User:
    for field in ("full_name", "headline", "location", "target_role", "phone"):
        if field in changes and changes[field] is not None:
            value = str(changes[field]).strip()
            setattr(user, field, value or None)
    db.session.commit()
    return user


def change_password(user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise ApiError("Current password is incorrect", 401)
    if len(new_password) < 8:
        raise ApiError("New password must be at least 8 characters", 422)
    user.password_hash = hash_password(new_password)
    db.session.commit()


def delete_account(user: User) -> None:
    """Delete the user and every private artifact (files + cascaded rows)."""
    for resume in user.resumes.all():
        delete_file(resume.storage_path)
    db.session.delete(user)
    db.session.commit()


def user_skills(user_id: int) -> list[str]:
    from ..models import Skill

    return [skill.name for skill in Skill.query.filter_by(user_id=user_id).all()]

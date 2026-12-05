"""Server-Sent Events for long-running agent jobs."""

from __future__ import annotations

from flask import Blueprint, Response, stream_with_context

from ..utils import progress
from ..utils.errors import ApiError
from ..utils.security import auth_required

bp = Blueprint("events", __name__, url_prefix="/api/events")


@bp.get("/<task_id>")
@auth_required
def stream_task(task_id: str):
    from flask import g

    owner = progress.owner_of(task_id)
    if owner is None:
        raise ApiError("Unknown task", 404)
    if owner != g.current_user.id:
        raise ApiError("Not allowed to view this task", 403)

    response = Response(
        stream_with_context(progress.stream(task_id)),
        mimetype="text/event-stream",
    )
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Accel-Buffering"] = "no"
    return response

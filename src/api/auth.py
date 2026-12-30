"""Local demo authentication with server-side cookie sessions."""

import hmac
import secrets
import time
from threading import Lock

from fastapi import HTTPException, Request

from .db import connect


COOKIE_NAME = "prodify_session"
SESSION_SECONDS = 3600
_sessions = {}
_lock = Lock()


def login_user(username, password):
    with connect("auth") as db:
        user = db.execute("SELECT user_id,username,password,role,team_id,team_name FROM users WHERE username=? COLLATE NOCASE", (username,)).fetchone()
        if user is None or not hmac.compare_digest(str(user["password"]), password):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return {key: user[key] for key in ("user_id", "username", "role", "team_id", "team_name")}


def start_session(user):
    session_id = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        for expired_id, (_, expires_at) in list(_sessions.items()):
            if expires_at <= now:
                del _sessions[expired_id]
        _sessions[session_id] = (user["user_id"], now + SESSION_SECONDS)
    return session_id


def end_session(session_id):
    if session_id:
        with _lock:
            _sessions.pop(session_id, None)


async def current_user(request: Request):
    session_id = request.cookies.get(COOKIE_NAME)
    if not session_id:
        raise HTTPException(status_code=401, detail="Login required")
    with _lock:
        session = _sessions.get(session_id)
        if session is None or session[1] <= time.time():
            _sessions.pop(session_id, None)
            raise HTTPException(status_code=401, detail="Session expired or invalid")
        user_id = session[0]
    with connect("auth") as db:
        row = db.execute("SELECT user_id,username,role,team_id,team_name FROM users WHERE user_id=?", (user_id,)).fetchone()
        if row is None:
            end_session(session_id)
            raise HTTPException(status_code=401, detail="Account no longer exists")
        return dict(row)


def scoped_team(db, user, requested):
    """Return the only team ID a report may use, or None for a portfolio role."""
    role = user["role"]
    if role == "TEAM":
        assigned = user["team_id"]
        if requested is not None and requested != assigned:
            raise HTTPException(status_code=403, detail="Team access denied")
        return assigned
    if role == "SM":
        if requested is None:
            raise HTTPException(status_code=422, detail="team_id is required for Scrum Master")
        team = db.execute("SELECT 1 FROM team WHERE team_id=?", (requested,)).fetchone()
        if team is None:
            raise HTTPException(status_code=404, detail="Team not found")
        return requested
    if requested is not None:
        raise HTTPException(status_code=422, detail="This role uses portfolio reporting")
    return None


def authorize_source(user, team_id):
    if team_id is None and user["role"] in ("TEAM", "SM"):
        raise HTTPException(status_code=403, detail="Portfolio source access denied")
    if user["role"] == "TEAM" and team_id != user["team_id"]:
        raise HTTPException(status_code=403, detail="Team access denied")

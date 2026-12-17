"""
In-memory conversation state per (user_id, conversation_id).

Tracks the slot-filling state described in spec section 13 (subject,
description, category, priority, etc.) plus a pending action awaiting
confirmation (section 14), and a short rolling chat history to give the
LLM context. For a production deployment this would move to Redis/Mongo
keyed by session, but the interface stays the same either way.
"""
import time
import uuid

_SESSIONS: dict[str, dict] = {}
SESSION_TTL_SECONDS = 60 * 30


def new_conversation_id() -> str:
    return str(uuid.uuid4())


def _key(user_id: str, conversation_id: str) -> str:
    return f"{user_id}:{conversation_id}"


def get_session(user_id: str, conversation_id: str) -> dict:
    key = _key(user_id, conversation_id)
    now = time.time()
    session = _SESSIONS.get(key)
    if session and now - session["_touched"] < SESSION_TTL_SECONDS:
        session["_touched"] = now
        return session
    session = {
        "history": [],          # list of {"role": "user"/"assistant", "content": str}
        "slots": {},             # partially collected grievance fields
        "pending_action": None,  # {"action": str, "arguments": dict} awaiting yes/no
        "_touched": now,
    }
    _SESSIONS[key] = session
    return session


def save_session(user_id: str, conversation_id: str, session: dict):
    session["_touched"] = time.time()
    _SESSIONS[_key(user_id, conversation_id)] = session


def append_turn(session: dict, role: str, content: str):
    session["history"].append({"role": role, "content": content})
    session["history"] = session["history"][-12:]

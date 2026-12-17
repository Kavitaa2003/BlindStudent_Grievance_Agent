"""
Real, database-backed agent tools. Every function here:
  1. validates its arguments,
  2. relies on the caller's authenticated `user` dict (never trusts the LLM
     for identity — the JWT-derived user is injected by agent.py),
  3. delegates to the same service layer the REST API uses,
  4. returns a small structured dict, never raw Mongo documents.

The LLM is only ever allowed to pick a tool name + arguments; it cannot
run arbitrary queries.
"""
from fastapi import HTTPException

from app.schemas.grievance import GrievanceCreate, GrievanceUpdate, ResponseCreate
from app.services import grievance_service, notification_service, student_service


async def create_grievance(db, user, arguments: dict) -> dict:
    payload = GrievanceCreate(
        subject=arguments["subject"],
        description=arguments["description"],
        category=arguments.get("category", "Other"),
        priority=arguments.get("priority", "MEDIUM"),
        department=arguments.get("department"),
        attachments=arguments.get("attachments", []),
            isAnonymous=arguments.get("isAnonymous", False),
    )
    result = await grievance_service.create_grievance(db, user, payload)
    return {"ok": True, "grievance": result}


async def get_my_grievances(db, user, arguments: dict) -> dict:
    if user["role"] != "STUDENT":
        raise HTTPException(status_code=403, detail="This action is available to students only")
    results = await grievance_service.get_my_grievances(db, user["userId"], arguments.get("status"))
    return {"ok": True, "grievances": results, "count": len(results)}


async def get_pending_grievances(db, user, arguments: dict) -> dict:
    results = await grievance_service.get_pending_grievances(db, user)
    return {"ok": True, "grievances": results, "count": len(results)}


async def get_grievance_by_id(db, user, arguments: dict) -> dict:
    result = await grievance_service.get_grievance_by_id(db, arguments["grievance_id"], user)
    return {"ok": True, "grievance": result}


async def get_grievance_status(db, user, arguments: dict) -> dict:
    result = await grievance_service.get_grievance_status(db, arguments["grievance_id"], user)
    return {"ok": True, **result}


async def add_grievance_response(db, user, arguments: dict) -> dict:
    payload = ResponseCreate(text=arguments["text"])
    result = await grievance_service.add_grievance_response(db, arguments["grievance_id"], user, payload)
    return {"ok": True, **result}


async def update_grievance(db, user, arguments: dict) -> dict:
    payload = GrievanceUpdate(**{k: v for k, v in arguments.items() if k != "grievance_id"})
    result = await grievance_service.update_grievance(db, arguments["grievance_id"], user, payload)
    return {"ok": True, "grievance": result}


async def close_grievance(db, user, arguments: dict) -> dict:
    result = await grievance_service.close_grievance(db, arguments["grievance_id"], user)
    return {"ok": True, **result}


async def reopen_grievance(db, user, arguments: dict) -> dict:
    result = await grievance_service.reopen_grievance(db, arguments["grievance_id"], user)
    return {"ok": True, **result}


async def get_notifications(db, user, arguments: dict) -> dict:
    results = await notification_service.get_notifications(db, user["userId"], arguments.get("unread_only", False))
    return {"ok": True, "notifications": results, "count": len(results)}


async def mark_notification_read(db, user, arguments: dict) -> dict:
    result = await notification_service.mark_notification_read(db, user["userId"], arguments["notification_id"])
    return {"ok": True, **result}


async def get_student_profile(db, user, arguments: dict) -> dict:
    result = await student_service.get_student_profile(db, user["userId"])
    return {"ok": True, "profile": result}


async def get_dashboard_summary(db, user, arguments: dict) -> dict:
    result = await grievance_service.get_dashboard_summary(db, user)
    return {"ok": True, **result}

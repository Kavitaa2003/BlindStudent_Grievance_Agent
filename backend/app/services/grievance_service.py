"""
All grievance business logic and DB access lives here. Both the REST API
(app/routes/grievances.py) and the AI agent (app/agent/tools.py) call
into this same layer, so authorization rules are enforced exactly once
and can never be bypassed by the LLM.
"""
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.grievance import GrievanceStatus, STATUS_EXPLANATIONS
from app.schemas.grievance import GrievanceCreate, GrievanceUpdate, ResponseCreate
from app.services.notification_service import notify_user


def _new_grievance_id() -> str:
    return f"G{1000 + uuid.uuid4().int % 9000}"


def _serialize(doc: dict, viewer_role: str | None = None) -> dict:
    doc = dict(doc)
    doc.pop("_id", None)
    doc.pop("studentId", None)
    doc.pop("approvedBy", None)
    doc.setdefault("isAnonymous", False)
    doc["statusHistory"] = [
        {key: value for key, value in entry.items() if key in {"status", "changedAt"}}
        for entry in doc.get("statusHistory", [])
    ]
    responses = doc.get("responses", [])
    if viewer_role in ("ADMIN", "OFFICER") and doc.get("isAnonymous"):
        responses = [entry for entry in responses if entry.get("responderRole") == "OFFICER"]
    doc["responses"] = [
        {key: value for key, value in entry.items() if key in {"responderRole", "text", "createdAt"}}
        for entry in responses
    ]
    if viewer_role in ("ADMIN", "OFFICER"):
        doc.pop("attachments", None)
        if viewer_role == "OFFICER" or doc.get("isAnonymous"):
            doc.pop("student", None)
    for key in ("createdAt", "updatedAt", "resolvedAt", "closedAt", "approvedAt"):
        if doc.get(key) and not isinstance(doc[key], str):
            doc[key] = doc[key].isoformat()
    safe_fields = {
        "grievanceId", "isAnonymous", "subject", "description", "category", "department",
        "priority", "status", "assignedOfficer", "createdAt", "updatedAt", "resolvedAt",
        "closedAt", "approvedAt", "resolutionNotes", "rejectionReason", "statusHistory", "responses",
    }
    if viewer_role == "STUDENT":
        safe_fields.add("attachments")
    result = {key: value for key, value in doc.items() if key in safe_fields}
    if viewer_role == "ADMIN" and not result.get("isAnonymous") and doc.get("student"):
        result["student"] = {key: doc["student"].get(key) for key in ("name", "email")}
    return result


async def create_grievance(db: AsyncIOMotorDatabase, user: dict, payload: GrievanceCreate) -> dict:
    if user["role"] != "STUDENT":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only students can submit grievances")
    now = datetime.now(timezone.utc)
    doc = {
        "grievanceId": _new_grievance_id(),
        "studentId": user["userId"],
        "isAnonymous": payload.isAnonymous,
        "subject": payload.subject,
        "description": payload.description,
        "category": payload.category.value,
        "department": payload.department,
        "priority": payload.priority.value,
        "status": GrievanceStatus.SUBMITTED.value,
        "assignedOfficer": None,
        "attachments": payload.attachments,
        "responses": [],
        "createdAt": now,
        "updatedAt": now,
        "resolvedAt": None,
        "closedAt": None,
        "resolutionNotes": None,
        "rejectionReason": None,
        "statusHistory": [{"status": GrievanceStatus.SUBMITTED.value, "changedBy": user["userId"],
                   "changedAt": now.isoformat(), "note": "Submitted for admin approval"}],
    }
    await db.grievances.insert_one(doc)
    await db.audit_logs.insert_one({
        "userId": user["userId"], "action": "CREATE_GRIEVANCE",
        "grievanceId": doc["grievanceId"], "timestamp": now,
    })
    return _serialize(doc, user["role"])


async def _get_owned_or_403(db: AsyncIOMotorDatabase, grievance_id: str, user: dict) -> dict:
    doc = await db.grievances.find_one({"grievanceId": grievance_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Grievance {grievance_id} not found")
    if user["role"] == "STUDENT" and doc["studentId"] != user["userId"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own grievances")
    if user["role"] == "OFFICER" and doc.get("assignedOfficer") != user["userId"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This grievance is not assigned to you")
    return doc


async def get_my_grievances(db: AsyncIOMotorDatabase, student_id: str, status_filter: str | None = None) -> list[dict]:
    query = {"studentId": student_id}
    if status_filter:
        query["status"] = status_filter
    cursor = db.grievances.find(query).sort("createdAt", -1)
    return [_serialize(d, "STUDENT") async for d in cursor]


async def get_pending_grievances(db: AsyncIOMotorDatabase, user: dict) -> list[dict]:
    """Return role-scoped pending records with identifying fields redacted."""
    pending_statuses = [
        GrievanceStatus.SUBMITTED.value, GrievanceStatus.FORWARDED_TO_OFFICER.value,
        GrievanceStatus.ACKNOWLEDGED.value,
        GrievanceStatus.UNDER_REVIEW.value, GrievanceStatus.IN_PROGRESS.value,
        GrievanceStatus.REOPENED.value,
    ]
    query = {"status": {"$in": pending_statuses}}
    if user["role"] == "STUDENT":
        query["studentId"] = user["userId"]
    elif user["role"] == "OFFICER":
        query["assignedOfficer"] = user["userId"]
        query["status"] = {"$in": [s for s in pending_statuses if s != GrievanceStatus.SUBMITTED.value]}
    elif user["role"] == "ADMIN":
        query["status"] = GrievanceStatus.SUBMITTED.value
    cursor = db.grievances.find(query).sort("priority", -1)
    docs = [d async for d in cursor]
    return await _serialize_grievance_list(db, docs, user["role"])


async def get_grievance_by_id(db: AsyncIOMotorDatabase, grievance_id: str, user: dict) -> dict:
    doc = await _get_owned_or_403(db, grievance_id, user)
    if user["role"] == "ADMIN" and not doc.get("isAnonymous", False):
        student = await db.users.find_one({"userId": doc["studentId"]}, {"_id": 0, "name": 1, "email": 1})
        doc["student"] = {"name": student.get("name"), "email": student.get("email")} if student else None
    return _serialize(doc, user["role"])


async def list_grievances_for_user(db: AsyncIOMotorDatabase, user: dict, status_filter: str | None = None) -> list[dict]:
    if user["role"] == "STUDENT":
        query = {"studentId": user["userId"]}
    elif user["role"] == "OFFICER":
        query = {"assignedOfficer": user["userId"]}
    elif user["role"] == "ADMIN":
        query = {}
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unknown role")
    if status_filter:
        query["status"] = status_filter
    docs = [d async for d in db.grievances.find(query).sort("createdAt", -1)]
    return await _serialize_grievance_list(db, docs, user["role"])


async def _serialize_grievance_list(db, docs: list[dict], viewer_role: str) -> list[dict]:
    students = {}
    if viewer_role == "ADMIN":
        student_ids = list({d["studentId"] for d in docs if not d.get("isAnonymous", False) and d.get("studentId")})
        if student_ids:
            cursor = db.users.find({"userId": {"$in": student_ids}}, {"userId": 1, "name": 1, "email": 1})
            students = {p["userId"]: {"name": p.get("name"), "email": p.get("email")} async for p in cursor}
    results = []
    for raw in docs:
        doc = dict(raw)
        if viewer_role == "ADMIN" and not doc.get("isAnonymous", False):
            doc["student"] = students.get(doc.get("studentId"))
        results.append(_serialize(doc, viewer_role))
    return results


async def list_officers(db: AsyncIOMotorDatabase) -> list[dict]:
    cursor = db.users.find({"role": "OFFICER"}, {"_id": 0, "userId": 1, "name": 1, "email": 1, "department": 1})
    return [officer async for officer in cursor.sort("name", 1)]


async def _change_status(db, doc: dict, user: dict, next_status: str, note: str | None = None,
                         extra_updates: dict | None = None) -> dict:
    now = datetime.now(timezone.utc)
    updates = {"status": next_status, "updatedAt": now}
    updates.update(extra_updates or {})
    entry = {"status": next_status, "changedBy": user["userId"], "changedAt": now.isoformat(), "note": note}
    result = await db.grievances.update_one(
        {"grievanceId": doc["grievanceId"], "status": doc["status"]},
        {"$set": updates, "$push": {"statusHistory": entry}},
    )
    if result.modified_count != 1:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Grievance status changed; reload and retry")
    await db.audit_logs.insert_one({"userId": user["userId"], "action": f"STATUS_{next_status}",
                                    "grievanceId": doc["grievanceId"], "timestamp": now, "note": note})
    await notify_user(db, doc["studentId"], title="Grievance status updated",
                      message=f"Grievance {doc['grievanceId']} status changed to {next_status.replace('_', ' ').title()}.",
                      related_grievance_id=doc["grievanceId"])
    updated = await db.grievances.find_one({"grievanceId": doc["grievanceId"]})
    if user["role"] == "ADMIN" and not updated.get("isAnonymous", False):
        student = await db.users.find_one({"userId": updated.get("studentId")}, {"_id": 0, "name": 1, "email": 1})
        updated["student"] = {"name": student.get("name"), "email": student.get("email")} if student else None
    return _serialize(updated, user["role"])


async def approve_grievance(db: AsyncIOMotorDatabase, grievance_id: str, admin: dict, officer_id: str) -> dict:
    if admin["role"] != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can approve grievances")
    doc = await db.grievances.find_one({"grievanceId": grievance_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found")
    if doc["status"] != GrievanceStatus.SUBMITTED.value:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only grievances awaiting admin approval can be approved")
    officer = await db.users.find_one({"userId": officer_id, "role": "OFFICER"})
    if not officer:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select a valid officer account")
    now = datetime.now(timezone.utc)
    result = await _change_status(db, doc, admin, GrievanceStatus.FORWARDED_TO_OFFICER.value,
                                  "Approved and assigned to an officer",
                                  {"assignedOfficer": officer_id, "approvedBy": admin["userId"], "approvedAt": now})
    await notify_user(db, officer_id, title="Grievance assigned",
                      message=f"Grievance {grievance_id} was approved and assigned to you.", related_grievance_id=grievance_id)
    return result


async def reject_grievance(db: AsyncIOMotorDatabase, grievance_id: str, admin: dict, reason: str) -> dict:
    if admin["role"] != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can reject grievances")
    doc = await db.grievances.find_one({"grievanceId": grievance_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found")
    if doc["status"] != GrievanceStatus.SUBMITTED.value:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only grievances awaiting admin approval can be rejected")
    return await _change_status(db, doc, admin, GrievanceStatus.REJECTED.value, reason, {"rejectionReason": reason})


async def get_grievance_status(db: AsyncIOMotorDatabase, grievance_id: str, user: dict) -> dict:
    doc = await _get_owned_or_403(db, grievance_id, user)
    status_val = doc["status"]
    return {
        "grievanceId": doc["grievanceId"],
        "status": status_val,
        "explanation": STATUS_EXPLANATIONS.get(GrievanceStatus(status_val), ""),
    }


async def add_grievance_response(db: AsyncIOMotorDatabase, grievance_id: str, user: dict, payload: ResponseCreate) -> dict:
    doc = await _get_owned_or_403(db, grievance_id, user)
    if user["role"] not in ("STUDENT", "OFFICER"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admins cannot add grievance responses")
    now = datetime.now(timezone.utc)
    response_entry = {
        "responderId": user["userId"], "responderRole": user["role"],
        "text": payload.text, "createdAt": now.isoformat(),
    }
    await db.grievances.update_one(
        {"grievanceId": grievance_id},
        {"$push": {"responses": response_entry}, "$set": {"updatedAt": now}},
    )
    if user["role"] != "STUDENT":
        await notify_user(
            db, doc["studentId"],
            title="New response on your grievance",
            message=f"You have received a new response for grievance {grievance_id}.",
            related_grievance_id=grievance_id,
        )
    return {"grievanceId": grievance_id, "response": response_entry}


async def update_grievance(db: AsyncIOMotorDatabase, grievance_id: str, user: dict, payload: GrievanceUpdate) -> dict:
    if user["role"] != "OFFICER":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the assigned officer can process a grievance")
    doc = await _get_owned_or_403(db, grievance_id, user)
    updates = payload.model_dump(exclude_unset=True)
    requested_status = updates.get("status")
    if requested_status is None:
        if not updates:
            return _serialize(doc)
        now = datetime.now(timezone.utc)
        await db.grievances.update_one(
            {"grievanceId": grievance_id, "assignedOfficer": user["userId"]},
            {"$set": {"resolutionNotes": updates["resolutionNotes"], "updatedAt": now}},
        )
        return _serialize(await db.grievances.find_one({"grievanceId": grievance_id}), "OFFICER")

    next_status = requested_status.value if hasattr(requested_status, "value") else requested_status
    allowed = {
        GrievanceStatus.FORWARDED_TO_OFFICER.value: {GrievanceStatus.UNDER_REVIEW.value},
        GrievanceStatus.ACKNOWLEDGED.value: {GrievanceStatus.UNDER_REVIEW.value},
        GrievanceStatus.UNDER_REVIEW.value: {GrievanceStatus.IN_PROGRESS.value, GrievanceStatus.RESOLVED.value},
        GrievanceStatus.IN_PROGRESS.value: {GrievanceStatus.UNDER_REVIEW.value, GrievanceStatus.RESOLVED.value},
        GrievanceStatus.REOPENED.value: {GrievanceStatus.UNDER_REVIEW.value, GrievanceStatus.IN_PROGRESS.value},
    }
    if next_status not in allowed.get(doc["status"], set()):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"Invalid status transition: {doc['status']} to {next_status}")
    extra = {"resolvedAt": datetime.now(timezone.utc) if next_status == GrievanceStatus.RESOLVED.value else None}
    if "resolutionNotes" in updates:
        extra["resolutionNotes"] = updates["resolutionNotes"]
    return await _change_status(db, doc, user, next_status, updates.get("resolutionNotes"), extra)


async def close_grievance(db: AsyncIOMotorDatabase, grievance_id: str, user: dict) -> dict:
    doc = await _get_owned_or_403(db, grievance_id, user)
    if user["role"] != "STUDENT" or doc["status"] != GrievanceStatus.RESOLVED.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the grievance owner can close a resolved grievance")
    now = datetime.now(timezone.utc)
    updated = await _change_status(db, doc, user, GrievanceStatus.CLOSED.value, "Closed by student", {"closedAt": now})
    return {"grievanceId": grievance_id, "status": updated["status"]}


async def reopen_grievance(db: AsyncIOMotorDatabase, grievance_id: str, user: dict) -> dict:
    doc = await _get_owned_or_403(db, grievance_id, user)
    if user["role"] != "STUDENT" or doc["status"] not in (GrievanceStatus.CLOSED.value, GrievanceStatus.RESOLVED.value):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the grievance owner can reopen a resolved or closed grievance")
    updated = await _change_status(db, doc, user, GrievanceStatus.REOPENED.value, "Reopened by student",
                                   {"closedAt": None, "resolvedAt": None})
    return {"grievanceId": grievance_id, "status": updated["status"]}


async def get_dashboard_summary(db: AsyncIOMotorDatabase, user: dict) -> dict:
    query = {} if user["role"] in ("ADMIN",) else (
        {"studentId": user["userId"]} if user["role"] == "STUDENT" else {"assignedOfficer": user["userId"]}
    )
    total = await db.grievances.count_documents(query)
    by_status = {}
    for s in [gs.value for gs in GrievanceStatus]:
        by_status[s] = await db.grievances.count_documents({**query, "status": s})
    return {"total": total, "byStatus": by_status}

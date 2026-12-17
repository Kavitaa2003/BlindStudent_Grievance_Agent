import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase


def _serialize(doc: dict) -> dict:
    doc = dict(doc)
    doc.pop("_id", None)
    if not isinstance(doc.get("createdAt"), str) and doc.get("createdAt"):
        doc["createdAt"] = doc["createdAt"].isoformat()
    return doc


async def notify_user(db: AsyncIOMotorDatabase, user_id: str, title: str, message: str,
                       related_grievance_id: str | None = None) -> dict:
    doc = {
        "notificationId": f"N{uuid.uuid4().int % 10_000_000:07d}",
        "userId": user_id, "title": title, "message": message,
        "relatedGrievanceId": related_grievance_id, "read": False,
        "createdAt": datetime.now(timezone.utc),
    }
    await db.notifications.insert_one(doc)
    # Push over WebSocket if the user has a live connection.
    from app.services.ws_manager import ws_manager
    await ws_manager.send_to_user(user_id, {
        "type": "notification",
        "title": title, "message": message, "relatedGrievanceId": related_grievance_id,
    })
    return _serialize(doc)


async def get_notifications(db: AsyncIOMotorDatabase, user_id: str, unread_only: bool = False) -> list[dict]:
    query = {"userId": user_id}
    if unread_only:
        query["read"] = False
    cursor = db.notifications.find(query).sort("createdAt", -1)
    return [_serialize(d) async for d in cursor]


async def mark_notification_read(db: AsyncIOMotorDatabase, user_id: str, notification_id: str) -> dict:
    doc = await db.notifications.find_one({"notificationId": notification_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if doc["userId"] != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your notification")
    await db.notifications.update_one({"notificationId": notification_id}, {"$set": {"read": True}})
    return {"notificationId": notification_id, "read": True}

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database.mongodb import get_db
from app.middleware.auth import get_current_user
from app.services import notification_service

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(unread_only: bool = False, user: dict = Depends(get_current_user),
                              db: AsyncIOMotorDatabase = Depends(get_db)):
    return await notification_service.get_notifications(db, user["userId"], unread_only)


@router.put("/{notification_id}/read")
async def mark_read(notification_id: str, user: dict = Depends(get_current_user),
                     db: AsyncIOMotorDatabase = Depends(get_db)):
    return await notification_service.mark_notification_read(db, user["userId"], notification_id)

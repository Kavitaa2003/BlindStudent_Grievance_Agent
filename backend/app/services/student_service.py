from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase


async def get_student_profile(db: AsyncIOMotorDatabase, user_id: str) -> dict:
    doc = await db.users.find_one({"userId": user_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return {
        "userId": doc["userId"], "name": doc["name"], "email": doc["email"],
        "role": doc["role"], "department": doc.get("department"),
        "isBlindOrVisuallyImpaired": doc.get("isBlindOrVisuallyImpaired", False),
        "accessibilitySettings": doc.get("accessibilitySettings", {}),
    }


async def update_accessibility_settings(db: AsyncIOMotorDatabase, user_id: str, settings: dict) -> dict:
    await db.users.update_one({"userId": user_id}, {"$set": {"accessibilitySettings": settings}})
    return settings

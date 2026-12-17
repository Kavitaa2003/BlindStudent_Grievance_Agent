import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.middleware.auth import hash_password, verify_password, create_access_token
from app.schemas.auth import RegisterRequest, LoginRequest


def _new_user_id() -> str:
    return f"U{uuid.uuid4().int % 10_000_000:07d}"


async def register_user(db: AsyncIOMotorDatabase, payload: RegisterRequest) -> dict:
    existing = await db.users.find_one({"email": payload.email})
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    now = datetime.now(timezone.utc)
    user_doc = {
        "userId": _new_user_id(),
        "name": payload.name,
        "email": payload.email,
        "passwordHash": hash_password(payload.password),
        # Public self-registration must never grant privileged roles.
        "role": "STUDENT",
        "department": payload.department,
        "isBlindOrVisuallyImpaired": payload.isBlindOrVisuallyImpaired,
        "accessibilitySettings": {
            "speechToText": True,
            "textToSpeech": True,
            "autoSpeak": True,
            "speechRate": 1.0,
            "highContrast": False,
            "largeText": False,
            "reducedMotion": False,
        },
        "createdAt": now,
        "updatedAt": now,
    }
    await db.users.insert_one(user_doc)
    token = create_access_token(user_doc["userId"], user_doc["role"])
    return {"access_token": token, "user": _public_user(user_doc)}


async def login_user(db: AsyncIOMotorDatabase, payload: LoginRequest) -> dict:
    user_doc = await db.users.find_one({"email": payload.email})
    if not user_doc or not verify_password(payload.password, user_doc["passwordHash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token(user_doc["userId"], user_doc["role"])
    return {"access_token": token, "user": _public_user(user_doc)}


def _public_user(user_doc: dict) -> dict:
    return {
        "userId": user_doc["userId"],
        "name": user_doc["name"],
        "email": user_doc["email"],
        "role": user_doc["role"],
        "department": user_doc.get("department"),
        "isBlindOrVisuallyImpaired": user_doc.get("isBlindOrVisuallyImpaired", False),
        "accessibilitySettings": user_doc.get("accessibilitySettings", {}),
    }

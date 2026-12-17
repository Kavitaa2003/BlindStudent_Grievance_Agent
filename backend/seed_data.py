"""
Seed fictional demo data: students, an officer, an admin, and a few
grievances/notifications, so the app is usable immediately after setup.
Existing records are preserved; only missing demo records are inserted.

Run with:  python seed_data.py
"""
import asyncio
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient

from app.config import settings
from app.middleware.auth import hash_password


async def seed():
    client = AsyncIOMotorClient(settings.mongo_uri)
    db = client[settings.mongo_db_name]

    now = datetime.now(timezone.utc)
    default_accessibility = {
        "speechToText": True, "textToSpeech": True, "autoSpeak": True,
        "speechRate": 1.0, "highContrast": False, "largeText": False, "reducedMotion": False,
    }

    users = [
        {"userId": "U1001", "name": "Aisha Khan", "email": "student@example.com",
         "passwordHash": hash_password("Student@123"), "role": "STUDENT", "department": None,
         "isBlindOrVisuallyImpaired": True, "accessibilitySettings": default_accessibility,
         "createdAt": now, "updatedAt": now},
        {"userId": "U2001", "name": "Ravi Officer", "email": "officer@example.com",
         "passwordHash": hash_password("Officer@123"), "role": "OFFICER", "department": "Examination Cell",
         "isBlindOrVisuallyImpaired": False, "accessibilitySettings": default_accessibility,
         "createdAt": now, "updatedAt": now},
        {"userId": "U3001", "name": "Priya Admin", "email": "admin@example.com",
         "passwordHash": hash_password("Admin@123"), "role": "ADMIN", "department": None,
         "isBlindOrVisuallyImpaired": False, "accessibilitySettings": default_accessibility,
         "createdAt": now, "updatedAt": now},
    ]
    inserted_users = 0
    for user in users:
        existing = await db.users.find_one({"$or": [{"userId": user["userId"]}, {"email": user["email"]}]})
        if not existing:
            await db.users.insert_one(user)
            inserted_users += 1

    grievances = [
        {"grievanceId": "G1024", "studentId": "U1001", "subject": "Incorrect exam date",
         "description": "My examination timetable shows the wrong date for the Data Structures exam.",
         "category": "Examination", "department": "Examination Cell", "priority": "HIGH",
         "status": "UNDER_REVIEW", "assignedOfficer": "U2001", "attachments": [], "responses": [],
         "createdAt": now, "updatedAt": now, "resolvedAt": None, "closedAt": None},
        {"grievanceId": "G1025", "studentId": "U1001", "subject": "Scholarship not credited",
         "description": "My merit scholarship for this semester has not been credited yet.",
         "category": "Scholarship", "department": None, "priority": "MEDIUM",
         "status": "SUBMITTED", "assignedOfficer": None, "attachments": [], "responses": [],
         "createdAt": now, "updatedAt": now, "resolvedAt": None, "closedAt": None},
    ]
    inserted_grievances = 0
    for grievance in grievances:
        if not await db.grievances.find_one({"grievanceId": grievance["grievanceId"]}):
            await db.grievances.insert_one(grievance)
            inserted_grievances += 1

    notifications = [
        {"notificationId": "N0001", "userId": "U1001", "title": "Grievance under review",
         "message": "Your grievance G1024 is now under review.", "relatedGrievanceId": "G1024",
         "read": False, "createdAt": now},
    ]
    inserted_notifications = 0
    for notification in notifications:
        if not await db.notifications.find_one({"notificationId": notification["notificationId"]}):
            await db.notifications.insert_one(notification)
            inserted_notifications += 1

    print(f"Demo data ready: {inserted_users} users, {inserted_grievances} grievances, and {inserted_notifications} notifications added.")
    print("Demo credentials:")
    print("  Student -> student@example.com / Student@123")
    print("  Officer -> officer@example.com / Officer@123")
    print("  Admin   -> admin@example.com / Admin@123")

    client.close()


if __name__ == "__main__":
    asyncio.run(seed())

"""
Mongo connection + index setup. This module owns the ONLY database handle
in the application. The AI agent never imports this directly — it only
calls functions in app/agent/tools.py, which call the services in
app/services/, which use this module. That separation is what guarantees
the LLM can never touch the database directly or bypass authorization.
"""
import logging
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import settings

logger = logging.getLogger("db")

client: AsyncIOMotorClient | None = None
db = None


async def connect_to_mongo():
    global client, db
    client = AsyncIOMotorClient(settings.mongo_uri)
    db = client[settings.mongo_db_name]
    await _ensure_indexes()
    logger.info("Connected to MongoDB at %s / db=%s", settings.mongo_uri, settings.mongo_db_name)


async def close_mongo_connection():
    global client
    if client:
        client.close()
        logger.info("MongoDB connection closed")


async def _ensure_indexes():
    await db.users.create_index("email", unique=True)
    await db.grievances.create_index("grievanceId", unique=True)
    await db.grievances.create_index("studentId")
    await db.grievances.create_index("status")
    await db.grievances.create_index("priority")
    await db.grievances.create_index("category")
    await db.grievances.create_index("assignedOfficer")
    await db.notifications.create_index("userId")
    await db.notifications.create_index("read")
    await db.audit_logs.create_index("userId")
    await db.audit_logs.create_index("timestamp")


def get_db():
    if db is None:
        raise RuntimeError("Database not initialized. Call connect_to_mongo() first.")
    return db

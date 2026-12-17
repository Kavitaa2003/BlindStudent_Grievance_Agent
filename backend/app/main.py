import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database.mongodb import connect_to_mongo, close_mongo_connection
from app.routes import auth, grievances, notifications, agent, attachments, ws

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="College Grievance AI Agent",
    description="Voice-first accessible grievance system for blind students, powered by a local AI agent.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    await connect_to_mongo()


@app.on_event("shutdown")
async def on_shutdown():
    await close_mongo_connection()


@app.get("/api/health")
async def health():
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(grievances.router)
app.include_router(notifications.router)
app.include_router(agent.router)
app.include_router(attachments.router)
app.include_router(ws.router)

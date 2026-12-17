from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.agent.agent import handle_message
from app.database.mongodb import get_db
from app.middleware.auth import get_current_user
from app.schemas.agent import AgentChatRequest, AgentChatResponse

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.post("/chat", response_model=AgentChatResponse)
async def chat(payload: AgentChatRequest, user: dict = Depends(get_current_user),
               db: AsyncIOMotorDatabase = Depends(get_db)):
    result = await handle_message(db, user, payload.message, payload.conversation_id, payload.language)
    return AgentChatResponse(**result)

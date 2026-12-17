from pydantic import BaseModel


class AgentChatRequest(BaseModel):
    message: str
    language: str = "en-US"
    # Optional client-held conversation id so the server can retrieve
    # in-progress multi-turn state (e.g. mid-way through filing a grievance).
    conversation_id: str | None = None


class AgentChatResponse(BaseModel):
    response: str
    action: str | None = None
    data: dict | list | None = None
    conversation_id: str
    awaiting_confirmation: bool = False
    source: str = "llm"  # "llm" or "fallback"

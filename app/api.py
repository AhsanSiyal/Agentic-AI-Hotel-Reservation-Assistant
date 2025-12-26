from pydantic import BaseModel, Field
from typing import Any, Optional, Dict

class ChatRequest(BaseModel):
    thread_id: str = Field(..., description="Conversation/thread id for persistence")
    message: str = ""
    resume: Optional[Dict[str, Any]] = None  # e.g. {"approved": true}

class ChatResponse(BaseModel):
    thread_id: str
    reply: str
    interrupted: bool = False
    interrupt_payload: Optional[Dict[str, Any]] = None

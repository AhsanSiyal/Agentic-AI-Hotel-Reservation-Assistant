from __future__ import annotations

from typing import TypedDict, Any, Dict, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str

    # HITL
    _awaiting_confirmation: Dict[str, Any]
    _resume_decision: bool
    _cancel_tools: bool

    # NEW: store tool calls safely outside OpenAI message list
    _pending_tool_calls: list[dict]

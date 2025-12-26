from __future__ import annotations
from typing import Literal, Set

from langchain_core.messages import SystemMessage, ToolMessage, AIMessage
from langchain_openai import ChatOpenAI
try:
    from langchain_openai import AzureChatOpenAI
except Exception:
    AzureChatOpenAI = None  # type: ignore

from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from app.settings import settings
from app.agent.state import AgentState
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.tools import (
    tool_list_hotels,
    tool_find_hotel,
    tool_get_hotel_rooms_by_name,
    tool_list_room_types_in_city,
    tool_availability_by_hotel_name,
    tool_cheapest_options,
    tool_list_reservations,
    tool_create_reservation,
    tool_cancel_reservation,
)

TOOLS = [
    tool_list_hotels,
    tool_find_hotel,
    tool_get_hotel_rooms_by_name,
    tool_list_room_types_in_city,
    tool_availability_by_hotel_name,
    tool_cheapest_options,
    tool_list_reservations,
    tool_create_reservation,
    tool_cancel_reservation,
]

CRITICAL_TOOL_NAMES = {"tool_create_reservation", "tool_cancel_reservation"}


def _make_llm():
    if settings.using_azure():
        if AzureChatOpenAI is None:
            raise RuntimeError("AzureChatOpenAI not available in this installed langchain-openai version.")
        return AzureChatOpenAI(
            api_key=settings.AZURE_OPENAI_API_KEY,
            azure_endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_version=settings.AZURE_OPENAI_API_VERSION,
            azure_deployment=settings.AZURE_OPENAI_DEPLOYMENT,
            temperature=0.2,
        )
    return ChatOpenAI(
        api_key=settings.OPENAI_API_KEY,
        model=settings.OPENAI_MODEL,
        temperature=0.2,
    )

llm = _make_llm().bind_tools(TOOLS)
tool_node = ToolNode(TOOLS)


def _sanitize_messages(messages: list):
    """
    Prevent OpenAI tool-order errors by removing:
    - leading ToolMessages
    - any assistant message with tool_calls that is not followed by ToolMessages
      that respond to ALL tool_call_ids
    """
    if not messages:
        return messages

    # Remove leading tool messages
    while messages and isinstance(messages[0], ToolMessage):
        messages.pop(0)

    cleaned = []
    i = 0
    n = len(messages)
    while i < n:
        m = messages[i]
        tc = getattr(m, "tool_calls", None) or []

        # If assistant/tool-call message exists, ensure it is followed by tool responses
        if tc and isinstance(m, AIMessage):
            expected: Set[str] = set()
            for c in tc:
                tid = c.get("id") or c.get("tool_call_id")
                if tid:
                    expected.add(tid)

            # gather subsequent ToolMessages
            j = i + 1
            got: Set[str] = set()
            while j < n and isinstance(messages[j], ToolMessage):
                if getattr(messages[j], "tool_call_id", None):
                    got.add(messages[j].tool_call_id)
                j += 1

            # if missing any tool response, DROP this assistant tool-call message
            if expected and not expected.issubset(got):
                i += 1
                continue

            cleaned.append(m)
            # include the tool messages too (they are valid)
            for k in range(i + 1, j):
                cleaned.append(messages[k])
            i = j
            continue

        cleaned.append(m)
        i += 1

    return cleaned


def start_router(state: AgentState) -> Literal["resume_router", "llm"]:
    if state.get("_resume_decision") is not None:
        return "resume_router"
    return "llm"


async def llm_node(state: AgentState) -> AgentState:
    incoming = list(state.get("messages", []) or [])
    incoming = _sanitize_messages(incoming)

    if not incoming or not isinstance(incoming[0], SystemMessage):
        incoming = [SystemMessage(content=SYSTEM_PROMPT)] + incoming

    resp = await llm.ainvoke(incoming)
    return {"messages": incoming + [resp]}


def safety_gate_node(state: AgentState) -> AgentState:
    msgs = list(state.get("messages", []) or [])
    msgs = _sanitize_messages(msgs)
    if not msgs:
        state["messages"] = msgs
        return state

    last = msgs[-1]
    tool_calls = getattr(last, "tool_calls", []) or []
    critical = [c for c in tool_calls if c.get("name") in CRITICAL_TOOL_NAMES]
    if not critical:
        state["messages"] = msgs
        return state

    # Store critical tool calls outside messages
    state["_pending_tool_calls"] = critical

    # Replace last assistant message with NO tool_calls
    safe_last = AIMessage(content=getattr(last, "content", "") or "")
    state["messages"] = msgs[:-1] + [safe_last]

    state["_awaiting_confirmation"] = {
        "type": "confirm_action",
        "message": "I’m ready to complete a booking/cancellation. Do you approve?",
        "tool_calls": critical,
        "how_to_resume": {"approved": True},
    }
    return state


def resume_router_node(state: AgentState) -> AgentState:
    approved = bool(state.pop("_resume_decision"))
    state.pop("_awaiting_confirmation", None)

    if not approved:
        state["_cancel_tools"] = True
        state["messages"] = list(state.get("messages", []) or []) + [
            AIMessage(content="Okay — I won’t proceed with that action. What would you like instead?")
        ]
        state.pop("_pending_tool_calls", None)
        return state

    return state


def inject_tool_calls_node(state: AgentState) -> AgentState:
    pending = state.get("_pending_tool_calls") or []
    if not pending:
        return state
    state["messages"] = list(state.get("messages", []) or []) + [AIMessage(content="", tool_calls=pending)]
    return state


def route_after_llm(state: AgentState) -> Literal["safety_gate", "end"]:
    last = state["messages"][-1]
    tool_calls = getattr(last, "tool_calls", None)
    return "safety_gate" if tool_calls else "end"


def route_after_safety(state: AgentState) -> Literal["end", "tools"]:
    if state.get("_awaiting_confirmation"):
        return "end"
    return "tools"


def route_after_resume(state: AgentState) -> Literal["inject", "end"]:
    if state.get("_cancel_tools"):
        state.pop("_cancel_tools", None)
        return "end"
    if state.get("_pending_tool_calls"):
        return "inject"
    return "end"


def route_after_inject(state: AgentState) -> Literal["tools"]:
    return "tools"


def route_after_tools(state: AgentState) -> Literal["llm"]:
    state.pop("_pending_tool_calls", None)
    return "llm"


def build_graph():
    g = StateGraph(AgentState)

    g.add_node("resume_router", resume_router_node)
    g.add_node("inject_tool_calls", inject_tool_calls_node)
    g.add_node("llm", llm_node)
    g.add_node("safety_gate", safety_gate_node)
    g.add_node("tools", tool_node)

    g.add_conditional_edges(START, start_router, {"resume_router": "resume_router", "llm": "llm"})
    g.add_conditional_edges("resume_router", route_after_resume, {"inject": "inject_tool_calls", "end": END})

    g.add_conditional_edges("inject_tool_calls", route_after_inject, {"tools": "tools"})
    g.add_conditional_edges("tools", route_after_tools, {"llm": "llm"})

    g.add_conditional_edges("llm", route_after_llm, {"safety_gate": "safety_gate", "end": END})
    g.add_conditional_edges("safety_gate", route_after_safety, {"end": END, "tools": "tools"})

    return g

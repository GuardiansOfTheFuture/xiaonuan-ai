"""
LangGraph 编排器 — 并行执行 + ReAct 工具调用
Author: ch

图谱:
        ┌─ perception ─┐
  START ┤              ├─→ persona → knowledge → response(ReAct) → END
        └─ memory ─────┘

LangGraph 特性展示:
  - StateGraph: AgentState 在节点间流转
  - Fan-out/Fan-in: perception 和 memory 并行执行，汇聚到 persona
  - 消息累积 Reducer: operator.add 自动合并 messages
  - ReAct 循环: response 节点内 LLM 自主决定工具调用
"""

import asyncio
import logging
import json
from backend.roles import retired
from pydantic import BaseModel
from langgraph.graph import StateGraph, END, START
from backend.agents.state import AgentState
from backend.agents.perception_agent import perception_node
from backend.agents.memory_agent import memory_node
from backend.agents.persona_agent import persona_node
from backend.agents.knowledge_agent import knowledge_retrieval_node
from backend.agents.response_agent import response_node, response_stream


class ChatResult(BaseModel):
    emotion: str
    intent: str
    thinking: str
    response: str
    voice_url: str = ""


class StreamEvent(BaseModel):
    type: str
    content: str = ""


def optional(node, fallback):
    """Only optional enrichment may degrade. Never replay response or tool actions."""
    async def invoke(state: AgentState):
        try:
            return await asyncio.wait_for(node(state), timeout=12)
        except Exception as error:
            logging.getLogger(__name__).warning("跳过可选节点 %s (%s)", node.__name__, type(error).__name__)
            return dict(fallback)
    return invoke


def build_graph(*, stream=False):
    """构建 LangGraph 状态图 — perception 和 memory 并行执行"""
    workflow = StateGraph(AgentState)

    # 注册节点
    workflow.add_node("perception", optional(perception_node, {"emotion": "平静", "intent": "闲聊"}))
    workflow.add_node("memory", optional(memory_node, {"user_profile": ""}))
    workflow.add_node("persona", persona_node)
    workflow.add_node("knowledge", optional(knowledge_retrieval_node, {"retrieved_context": ""}))
    if not stream:
        workflow.add_node("response", response_node)

    # Fan-out: perception 和 memory 从 START 并行出发
    workflow.add_edge(START, "perception")
    workflow.add_edge(START, "memory")

    # Fan-in: 两者完成后汇聚到 persona
    workflow.add_edge(["perception", "memory"], "persona")

    # 后续串行
    workflow.add_edge("persona", "knowledge")
    if stream:
        workflow.add_edge("knowledge", END)
    else:
        workflow.add_edge("knowledge", "response")
        workflow.add_edge("response", END)

    return workflow.compile()


graph = build_graph()
preparation = build_graph(stream=True)


def initial_state(user_message, chat_history, character_id, saved_preferences) -> AgentState:
    if retired(character_id):
        raise ValueError("角色不可用")
    return {
        "user_message": user_message, "character_id": character_id,
        "saved_preferences": saved_preferences,
        "messages": list(chat_history) if chat_history else [],
        "emotion": "", "intent": "", "user_profile": "",
        "persona_guidance": "", "retrieved_context": "",
        "thinking": "", "final_response": "",
        "wants_voice": False, "voice_url": "",
    }


async def chat(user_message: str, chat_history: list | None = None, character_id: str = "sweet", *, saved_preferences: str = "") -> ChatResult:
    """非流式对话 — 通过 LangGraph 图执行"""
    state = initial_state(user_message, chat_history, character_id, saved_preferences)
    result = await graph.ainvoke(state)
    return ChatResult(
        emotion=result.get("emotion", ""),
        intent=result.get("intent", ""),
        thinking=_build_thinking(result),
        response=result.get("final_response", ""),
        voice_url=result.get("voice_url", ""),
    )


async def chat_stream(user_message: str, chat_history: list | None = None, character_id: str = "sweet", *, saved_preferences: str = "", learn: bool = False):
    """与非流式请求共用同一套 LangGraph 前置节点。"""
    inputs = initial_state(user_message, chat_history, character_id, saved_preferences)
    inputs["learn"] = learn
    state = await preparation.ainvoke(inputs)
    # yield thinking 事件
    yield StreamEvent(type="thinking", content=_build_thinking(state))

    # ── 阶段 3: response ReAct 循环 ──
    voice_url = ""
    async for event in response_stream(state):
        etype = event.get("type", "") if isinstance(event, dict) else getattr(event, "type", "")
        econtent = event.get("content", "") if isinstance(event, dict) else getattr(event, "content", "")

        if etype == "token":
            yield StreamEvent(type="token", content=econtent)
        elif etype == "tool_call":
            tool_name = event.get("name", "") if isinstance(event, dict) else ""
            yield StreamEvent(type="tool_call", content=tool_name)
        elif etype == "tool_result":
            tool_name = event.get("name", "") if isinstance(event, dict) else ""
            result_preview = event.get("result", "")[:100] if isinstance(event, dict) else ""
            yield StreamEvent(type="tool_result", content=f"{tool_name}: {result_preview}")
        elif etype == "voice":
            voice_url = econtent
        elif etype == "done":
            break

    # ── 阶段 4: 语音 URL ──
    if voice_url:
        yield StreamEvent(type="voice", content=voice_url)

    # Consumed by the authenticated WS boundary only, never forwarded to the client.
    if learn and state.get("proposals"):
        yield StreamEvent(type="memory_proposal", content=json.dumps(state["proposals"],ensure_ascii=False))
    yield StreamEvent(type="done")


def _build_thinking(state):
    """Keep the legacy status event without presenting guesses about the user."""
    return "正在整理资料" if state.get("retrieved_context") else "正在回复"

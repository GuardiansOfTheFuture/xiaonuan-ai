"""Use real LangGraph with controlled enrichment and response nodes."""
import importlib.util
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("langgraph"), "needs LangGraph")
class ChatGraphTest(unittest.IsolatedAsyncioTestCase):
    async def test_shared_preparation_optional_failure_and_role_boundary(self):
        calls = []

        async def perception(state):
            return {"emotion": "开心", "intent": "闲聊"}

        async def memory(state):
            raise TimeoutError()

        async def persona(state):
            calls.append(state["user_message"])
            self.assertEqual(state["user_profile"], "")
            self.assertEqual(state["emotion"], "开心")
            return {"persona_guidance": "热情"}

        async def knowledge(state):
            return {"retrieved_context": "示例"}

        async def response(state):
            return {"final_response": state["persona_guidance"]}

        async def stream(state):
            yield {"type": "token", "content": state["persona_guidance"]}
            yield {"type": "done"}

        agents = {
            "perception_agent": SimpleNamespace(perception_node=perception),
            "memory_agent": SimpleNamespace(memory_node=memory),
            "persona_agent": SimpleNamespace(persona_node=persona),
            "knowledge_agent": SimpleNamespace(knowledge_retrieval_node=knowledge),
            "response_agent": SimpleNamespace(response_node=response, response_stream=stream),
        }
        with patch.dict(sys.modules, {"backend.agents."+k: v for k,v in agents.items()}):
            from backend.agents.orchestrator import chat, chat_stream
            from backend.roles import RETIRED_ID
            result = await chat("同步")
            events = [event async for event in chat_stream("流式")]
            self.assertEqual(result.response, "热情")
            self.assertEqual([e.type for e in events], ["thinking", "token", "done"])
            self.assertEqual(events[1].content, result.response)
            with self.assertRaises(ValueError):
                await chat("不可用", character_id=RETIRED_ID)
            self.assertEqual(calls, ["同步", "流式"])

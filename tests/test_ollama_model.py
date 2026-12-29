import json
import unittest
from unittest import mock

from src.agent.model import (
    ModelResponse,
    OllamaModel,
    OllamaConfigurationError,
    TOOL_SCHEMAS,
    _to_ollama_messages,
)


def openai_style_tool_call(call_id, name, arguments):
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }


def openai_style_tool_result(call_id, name, content):
    return {
        "role": "tool",
        "tool_call_id": call_id,
        "name": name,
        "content": content,
    }


class OllamaMessageTranslationTests(unittest.TestCase):
    def test_translates_openai_style_messages(self):
        messages = [
            {"role": "system", "content": "be brief"},
            {"role": "user", "content": "find the refund window"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    openai_style_tool_call("c1", "search_policies", {"query": "refund window"})
                ],
            },
            openai_style_tool_result("c1", "search_policies", '{"total_chunks":1}'),
        ]
        out = _to_ollama_messages(messages)

        self.assertEqual([m["role"] for m in out], ["system", "user", "assistant", "tool"])
        self.assertEqual(out[0]["content"], "be brief")
        self.assertEqual(out[3]["content"], '{"total_chunks":1}')
        tool_calls = out[2]["tool_calls"]
        self.assertEqual(len(tool_calls), 1)
        self.assertEqual(tool_calls[0]["function"]["name"], "search_policies")
        self.assertEqual(tool_calls[0]["function"]["arguments"], {"query": "refund window"})

    def test_plain_messages_pass_through_roles(self):
        out = _to_ollama_messages([{"role": "user", "content": "hi"}])
        self.assertEqual(out, [{"role": "user", "content": "hi"}])


class OllamaModelFakeTransportTests(unittest.TestCase):
    def make_transport(self, responses):
        calls = []

        def transport(url, payload):
            calls.append((url, payload))
            return responses[min(len(calls) - 1, len(responses) - 1)]

        transport.calls = calls
        return transport

    def test_complete_parses_tool_calls_from_ollama_response(self):
        transport = self.make_transport(
            [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "search_policies",
                                    "arguments": json.dumps({"query": "refund window"}),
                                }
                            }
                        ],
                    }
                },
                {"message": {"role": "assistant", "content": "Policy found."}},
            ]
        )
        model = OllamaModel(
            model="qwen2.5:7b", base_url="http://localhost:11434", transport=transport
        )
        response = model.complete([{"role": "user", "content": "find the refund window"}])
        self.assertEqual(response.tool_calls[0].name, "search_policies")
        self.assertEqual(response.tool_calls[0].arguments, {"query": "refund window"})
        self.assertIsNone(response.content)

        final_response = model.complete([{"role": "user", "content": "find the refund window"}])
        self.assertEqual(final_response.tool_calls, [])
        self.assertEqual(final_response.content, "Policy found.")

    def test_complete_sends_expected_ollama_payload(self):
        transport = self.make_transport([{"message": {"role": "assistant", "content": "ok"}}])
        model = OllamaModel(
            model="qwen2.5:7b", base_url="http://localhost:11434", transport=transport
        )
        model.complete([{"role": "user", "content": "hi"}])
        url, payload = transport.calls[0]
        self.assertEqual(url, "http://localhost:11434/api/chat")
        self.assertEqual(payload["model"], "qwen2.5:7b")
        self.assertIs(payload["tools"], TOOL_SCHEMAS)
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["options"], {"temperature": 0})
        self.assertEqual([m["role"] for m in payload["messages"]], ["user"])

    def test_complete_raises_on_ollama_error_response(self):
        transport = self.make_transport([{"error": "model not found"}])
        model = OllamaModel(
            model="missing", base_url="http://localhost:11434", transport=transport
        )
        with self.assertRaises(OllamaConfigurationError):
            model.complete([{"role": "user", "content": "hi"}])

    def test_unreachable_server_raises_configuration_error(self):
        model = OllamaModel(model="qwen2.5:7b", base_url="http://127.0.0.1:1")
        with self.assertRaises(OllamaConfigurationError):
            model.complete([{"role": "user", "content": "hi"}])


class ProviderDispatchTests(unittest.TestCase):
    def test_run_agent_defaults_to_ollama_model(self):
        import os

        from src.agent import model as model_module
        from src.agent.loop import run_agent

        with mock.patch.dict(os.environ, {"MODEL_PROVIDER": "ollama"}):
            instances = []

            class FakeOllamaModel:
                def __init__(self, *args, **kwargs):
                    instances.append(self)

                def complete(self, messages):
                    return ModelResponse(content="from ollama")

            with mock.patch.object(model_module, "OllamaModel", FakeOllamaModel):
                result = run_agent("hello?")
        self.assertEqual(result.answer, "from ollama")
        self.assertEqual(len(instances), 1)

    def test_run_agent_uses_groq_when_provider_is_groq(self):
        import os

        from src.agent import model as model_module
        from src.agent.loop import run_agent

        with mock.patch.dict(os.environ, {"MODEL_PROVIDER": "groq"}):
            instances = []

            class FakeGroqModel:
                def __init__(self, *args, **kwargs):
                    instances.append(self)

                def complete(self, messages):
                    return ModelResponse(content="from groq")

            with mock.patch.object(model_module, "GroqModel", FakeGroqModel):
                result = run_agent("hello?")
        self.assertEqual(result.answer, "from groq")
        self.assertEqual(len(instances), 1)

    def test_default_provider_is_groq(self):
        from src.config import DEFAULT_MODEL_PROVIDER, get_model_provider

        self.assertEqual(DEFAULT_MODEL_PROVIDER, "groq")
        self.assertEqual(get_model_provider(), "groq")


if __name__ == "__main__":
    unittest.main()

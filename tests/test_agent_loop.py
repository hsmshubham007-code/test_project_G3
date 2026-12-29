import json
import tempfile
import unittest
from pathlib import Path
from src.agent.loop import run_agent
from src.agent.model import ModelResponse, ToolCall
from tests.test_sql_tool import make_db


class ScriptedModel:

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0
        self.seen_messages = []

    def complete(self, messages):
        self.seen_messages.append(messages)
        index = self.calls
        self.calls += 1
        item = self.script[min(index, len(self.script) - 1)]
        if callable(item):
            return item(messages, index)
        return item


def tool(name, arguments, call_id="c1"):
    return ModelResponse(tool_calls=[ToolCall(name=name, arguments=arguments, call_id=call_id)])


def final(text):
    return ModelResponse(content=text)


class AgentLoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.db_path = make_db(root)
        self.policy_dir = root / "policies"
        self.policy_dir.mkdir()
        (self.policy_dir / "refunds.md").write_text(
            "# Refund Policy\n\nCustomers may request a refund within 30 days "
            "of delivery.\n",
            encoding="utf-8",
        )
        self.log_dir = root / "logs"

    def tearDown(self):
        self.tmp.cleanup()

    def run_loop(self, script, question="q?", **kwargs):
        kwargs.setdefault("db_path", self.db_path)
        kwargs.setdefault("policy_dir", self.policy_dir)
        kwargs.setdefault("log_dir", self.log_dir)
        return run_agent(question, model=ScriptedModel(script), **kwargs)

    def test_policy_question_uses_search_tool_and_logs_every_step(self):
        result = self.run_loop(
            [
                tool("search_policies", {"query": "refund window"}),
                final("Policy (refunds.md) allows refunds within 30 days."),
            ],
            question="Within how many days can I request a refund?",
        )
        self.assertEqual(result.tools_used, ["search_policies"])
        self.assertEqual(result.stop_reason, "answered")
        self.assertIn("30 days", result.answer)

        entries = [
            json.loads(line)
            for line in Path(result.log_path).read_text(encoding="utf-8").splitlines()
        ]
        types = [e["type"] for e in entries]
        self.assertEqual(types, ["question", "tool_call", "observation", "final_answer"])
        self.assertEqual(entries[1]["tool"], "search_policies")
        self.assertEqual(entries[1]["arguments"], {"query": "refund window"})
        self.assertIn("refunds.md", json.dumps(entries[2]["observation"]))

    def test_db_question_inspects_schema_then_queries(self):
        def answer_from_rows(messages, _idx):
            tool_messages = [m for m in messages if m.get("role") == "tool"]
            self.assertTrue(any("150" in m["content"] for m in tool_messages))
            return final("There are 150 products.")

        result = self.run_loop(
            [
                tool("inspect_schema", {}, "c1"),
                tool("run_sql_readonly", {"sql": "SELECT COUNT(*) AS n FROM products"}, "c2"),
                answer_from_rows,
            ],
            question="How many products are there?",
        )
        self.assertEqual(result.tools_used, ["inspect_schema", "run_sql_readonly"])
        self.assertIn("150", result.answer)

    def test_tool_error_becomes_observation_and_loop_continues(self):
        def after_error(messages, _idx):
            contents = " ".join(m.get("content", "") for m in messages)
            self.assertIn("SQLValidationError", contents)
            return final("That operation is not allowed.")

        result = self.run_loop(
            [
                tool("run_sql_readonly", {"sql": "DELETE FROM products"}),
                after_error,
            ],
            question="Delete all products",
        )
        self.assertEqual(result.stop_reason, "answered")
        self.assertIn("not allowed", result.answer)

    def test_unknown_tool_becomes_observation(self):
        def after_unknown(messages, _idx):
            contents = " ".join(m.get("content", "") for m in messages)
            self.assertIn("Unknown tool", contents)
            return final("Recovered.")

        result = self.run_loop([tool("fly_to_moon", {}), after_unknown])
        self.assertIn("Recovered.", result.answer)

    def test_loop_cap_stops_runaway_agent(self):
        result = self.run_loop(
            [tool("inspect_schema", {})],
            max_iterations=3,
        )
        self.assertEqual(result.stop_reason, "loop_cap")
        self.assertEqual(result.steps, 3)

    def test_empty_question_rejected(self):
        with self.assertRaises(ValueError):
            run_agent("   ", model=ScriptedModel([final("x")]))


if __name__ == "__main__":
    unittest.main()

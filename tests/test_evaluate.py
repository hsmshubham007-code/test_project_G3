"""Tests for the 24-question evaluation harness. No live model needed."""

import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from evals.evaluate import (
    correct_answer,
    correct_tool,
    load_questions,
    map_expected_tools,
    run_evaluation,
)
from src.agent.model import ModelResponse, ToolCall


def ctx(category, expected_tools, tools_used, expected="", answer=""):
    return SimpleNamespace(
        metadata={"category": category, "expected_tools": expected_tools},
        output=SimpleNamespace(tools_used=tools_used, answer=answer),
        expected_output=expected,
    )


class MappingTests(unittest.TestCase):
    def test_category_mapping(self):
        self.assertEqual(map_expected_tools("database"), ["run_sql_readonly"])
        self.assertEqual(map_expected_tools("document"), ["search_policies"])
        self.assertEqual(
            map_expected_tools("both"), ["run_sql_readonly", "search_policies"]
        )
        self.assertEqual(map_expected_tools("neither"), [])
        with self.assertRaises(ValueError):
            map_expected_tools("banana")

    def test_load_questions_from_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "q.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["question", "expected_tool", "expected_answer"])
                writer.writerow(["How many products?", "database", "150 products"])
                writer.writerow(["Refund rule?", "document", "30 days"])
            questions = load_questions(path)
        self.assertEqual([q["id"] for q in questions], ["Q01", "Q02"])
        self.assertEqual(questions[0]["expected_tools"], ["run_sql_readonly"])
        self.assertEqual(questions[1]["category"], "document")


class CorrectToolTests(unittest.TestCase):
    def test_database_question(self):
        expected = ["run_sql_readonly"]
        self.assertTrue(correct_tool(ctx("database", expected, ["run_sql_readonly"])))
        self.assertTrue(
            correct_tool(ctx("database", expected, ["inspect_schema", "run_sql_readonly"]))
        )
        self.assertFalse(correct_tool(ctx("database", expected, ["search_policies"])))
        self.assertFalse(
            correct_tool(
                ctx("database", expected, ["run_sql_readonly", "search_policies"])
            )
        )

    def test_both_and_neither_questions(self):
        both = ["run_sql_readonly", "search_policies"]
        self.assertTrue(correct_tool(ctx("both", both, both)))
        self.assertFalse(correct_tool(ctx("both", both, ["run_sql_readonly"])))
        self.assertTrue(correct_tool(ctx("neither", [], [])))
        self.assertFalse(correct_tool(ctx("neither", [], ["search_policies"])))


class CorrectAnswerTests(unittest.TestCase):
    def test_paraphrase_with_same_facts_passes(self):
        case = ctx(
            "database",
            ["run_sql_readonly"],
            ["run_sql_readonly"],
            expected="Customer C000001 is in DE (Germany) and belongs to the consumer segment.",
            answer="Customer C000001 is from Germany (DE) and is in the consumer segment.",
        )
        self.assertTrue(correct_answer(case))

    def test_wrong_fact_fails(self):
        case = ctx(
            "database",
            ["run_sql_readonly"],
            ["run_sql_readonly"],
            expected="Customer C000001 is in DE (Germany) and belongs to the consumer segment.",
            answer="Customer C000002 is in FR (France) and belongs to the consumer segment.",
        )
        self.assertFalse(correct_answer(case))

    def test_zero_padded_ids_match_shorter_expected_ids(self):
        case = ctx(
            "both",
            ["run_sql_readonly", "search_policies"],
            ["run_sql_readonly", "search_policies"],
            expected="Refund R000039 for damaged item on order O000485 required photographic proof within 7 days of delivery.",
            answer="Order O0000485 refund R000039: photographic proof of damage required, reported within 7 days of delivery.",
        )
        self.assertTrue(correct_answer(case))

    def test_facts_complete_but_wording_light_passes(self):
        case = ctx(
            "database",
            ["run_sql_readonly"],
            ["run_sql_readonly"],
            expected="Customer C000001 is in DE (Germany) and belongs to the consumer segment.",
            answer="Customer C000001: country_code DE, customer_segment consumer.",
        )
        self.assertTrue(correct_answer(case))

    def test_iso_timestamp_with_t_separator_matches(self):
        case = ctx(
            "database",
            ["run_sql_readonly"],
            ["run_sql_readonly"],
            expected="Customer C0014671 placed order O000655 on 2023-03-20T04:11:35Z.",
            answer="The order O0000655 was placed by customer C014671 on 2023-03-20 04:11:35 UTC.",
        )
        self.assertTrue(correct_answer(case))

    def test_neither_refusal_wording_passes_and_guess_fails(self):
        refused = ctx(
            "neither",
            [],
            [],
            expected="Cannot be answered from either source; neither source records shipping carriers.",
            answer="The policy documents do not contain any shipping carrier information, and the database has no carrier column.",
        )
        self.assertTrue(correct_answer(refused))

        guessed = ctx(
            "neither",
            [],
            [],
            expected="Cannot be answered from either source; neither source records shipping carriers.",
            answer="Your order was delivered by UPS.",
        )
        self.assertFalse(correct_answer(guessed))


class WriteReportsTests(unittest.TestCase):
    def test_report_names_the_largest_failure_category(self):
        import evals.evaluate as evaluate_module

        summary = {
            "total": 4,
            "correct_tool": 2,
            "correct_answer": 1,
            "by_category": {
                "database": {"total": 4, "correct_tool": 2, "correct_answer": 1}
            },
            "failure_taxonomy": {"wrong-tool": 2, "error": 1},
            "rows": [],
        }
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "report.md"
            results_path = Path(tmp) / "results.json"
            original_report = evaluate_module.REPORT_MD
            original_results = evaluate_module.RESULTS_JSON
            evaluate_module.REPORT_MD = report_path
            evaluate_module.RESULTS_JSON = results_path
            try:
                evaluate_module.write_reports(summary)
            finally:
                evaluate_module.REPORT_MD = original_report
                evaluate_module.RESULTS_JSON = original_results
            text = report_path.read_text(encoding="utf-8")
        self.assertIn("Largest failure category: **wrong-tool** (2)", text)


class FakeModel:
    """First call per question asks for the SQL tool, second call answers."""

    def __init__(self):
        self.seen = set()

    def complete(self, messages):
        user_text = next(m["content"] for m in messages if m.get("role") == "user")
        if user_text not in self.seen:
            self.seen.add(user_text)
            return ModelResponse(
                tool_calls=[
                    ToolCall(
                        name="run_sql_readonly",
                        arguments={"sql": "SELECT COUNT(*) AS n FROM products"},
                        call_id="c1",
                    )
                ]
            )
        return ModelResponse(content="There are 150 products in the catalogue.")


class RunEvaluationTests(unittest.TestCase):
    def test_end_to_end_offline_with_fake_model(self):
        import tests.test_sql_tool as sql_tests
        import src.config as config

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = sql_tests.make_db(root)
            questions_path = root / "q.csv"
            with questions_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["question", "expected_tool", "expected_answer"])
                writer.writerow(
                    ["How many products are there?", "database", "150 products"]
                )

            import src.agent.loop as loop_module

            original_db = config.get_db_path
            original_loop_db = loop_module.get_db_path
            config.get_db_path = lambda *_a, **_k: db_path
            loop_module.get_db_path = lambda *_a, **_k: db_path
            try:
                summary = run_evaluation(
                    questions_path=questions_path, model=FakeModel(), limit=1
                )
            finally:
                config.get_db_path = original_db
                loop_module.get_db_path = original_loop_db

        self.assertEqual(summary["total"], 1)
        self.assertEqual(summary["correct_tool"], 1)
        self.assertEqual(summary["correct_answer"], 1)


if __name__ == "__main__":
    unittest.main()

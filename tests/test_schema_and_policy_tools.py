import tempfile
import unittest
from pathlib import Path
from tests.test_sql_tool import make_db
from src.tools.policy_tool import search_policies
from src.tools.schema_tool import inspect_schema


class InspectSchemaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = make_db(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_lists_all_tables(self):
        result = inspect_schema(db_path=self.db_path)
        self.assertEqual([t["table"] for t in result["tables"]], ["products"])
        self.assertEqual(result["tables"][0]["row_count"], 150)
        column_names = [c["name"] for c in result["tables"][0]["columns"]]
        self.assertEqual(column_names, ["id", "name", "price"])

    def test_single_table_and_unknown_table(self):
        result = inspect_schema(table_name="products", db_path=self.db_path)
        self.assertEqual(result["table"], "products")
        with self.assertRaises(ValueError):
            inspect_schema(table_name="nope", db_path=self.db_path)


class SearchPoliciesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "refunds.md").write_text(
            "# Refund Policy\n\nCustomers may request a refund within 30 days "
            "of delivery. Refunds are returned to the original payment method "
            "within 5 business days.\n",
            encoding="utf-8",
        )
        (root / "shipping.md").write_text(
            "# Shipping Policy\n\nOrders ship within 2 business days. "
            "Standard delivery takes 3 to 5 business days.\n",
            encoding="utf-8",
        )
        self.policy_dir = root

    def tearDown(self):
        self.tmp.cleanup()

    def test_returns_relevant_passage_with_source(self):
        result = search_policies(
            "How long do customers have to request a refund?",
            policy_dir=self.policy_dir,
        )
        self.assertTrue(result["passages"])
        top = result["passages"][0]
        self.assertEqual(top["source"], "refunds.md")
        self.assertIn("30 days", top["text"])
        self.assertTrue(top["chunk_id"].startswith("refunds.md#"))

    def test_empty_query_rejected(self):
        with self.assertRaises(ValueError):
            search_policies("   ", policy_dir=self.policy_dir)

    def test_no_match_returns_empty_list(self):
        result = search_policies(
            "unrelatedzebracontent", policy_dir=self.policy_dir
        )
        self.assertEqual(result["passages"], [])


if __name__ == "__main__":
    unittest.main()

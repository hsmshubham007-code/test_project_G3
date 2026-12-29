import unittest
from src.config import DEFAULT_DB_PATH
from src.tools.policy_tool import search_policies
from src.tools.schema_tool import inspect_schema
from src.tools.sql_tool import run_sql_readonly

@unittest.skipUnless(
    DEFAULT_DB_PATH.exists(), "ecommerce database not present in data/"
)
class RealDbToolTests(unittest.TestCase):
    def test_inspect_schema_lists_six_tables_with_counts(self):
        result = inspect_schema()
        counts = {t["table"]: t["row_count"] for t in result["tables"]}
        self.assertEqual(
            counts,
            {
                "customers": 20000,
                "order_items": 237537,
                "orders": 100000,
                "payments": 105388,
                "products": 1200,
                "refunds": 7910,
            },
        )

    def test_run_sql_counts_products(self):
        result = run_sql_readonly("SELECT COUNT(*) AS n FROM products")
        self.assertEqual(result["rows"][0][0], 1200)

    def test_run_sql_rejects_delete_on_real_db(self):
        from src.safety.validator import SQLValidationError

        with self.assertRaises(SQLValidationError):
            run_sql_readonly("DELETE FROM orders")

    def test_policy_search_with_empty_default_folder(self):
        result = search_policies("refund policy")
        self.assertIn("total_chunks", result)

if __name__ == "__main__":
    unittest.main()

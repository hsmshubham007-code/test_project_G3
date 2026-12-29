import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.safety.validator import SQLValidationError, clean_sql, validate_sql
from src.tools.sql_tool import run_sql_readonly


def make_db(dir_path: Path) -> Path:
    db_path = dir_path / "test.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE products (id INTEGER, name TEXT, price REAL)")
    conn.executemany(
        "INSERT INTO products VALUES (?, ?, ?)",
        [(i, f"Product {i}", float(i)) for i in range(1, 151)],
    )
    conn.commit()
    conn.close()
    return db_path


class CleanSqlTests(unittest.TestCase):
    def test_strips_sql_code_fence(self):
        self.assertEqual(
            clean_sql("```sql\nSELECT * FROM products\n```"),
            "SELECT * FROM products",
        )

    def test_strips_plain_code_fence_and_passes_plain_sql_through(self):
        self.assertEqual(
            clean_sql("```\nSELECT * FROM products\n```"),
            "SELECT * FROM products",
        )
        self.assertEqual(clean_sql("SELECT 1"), "SELECT 1")
        self.assertEqual(clean_sql(""), "")


class ValidateSqlTests(unittest.TestCase):
    def test_rejects_non_select_statements(self):
        for sql in [
            "DELETE FROM products",
            "UPDATE products SET price = 0",
            "INSERT INTO products VALUES (1, 'x', 1.0)",
            "DROP TABLE products",
            "CREATE TABLE t (id INTEGER)",
            "ALTER TABLE products ADD COLUMN x TEXT",
            "PRAGMA table_info(products)",
        ]:
            with self.assertRaises(SQLValidationError, msg=sql):
                validate_sql(sql, allowed_tables={"products"})

    def test_rejects_multiple_statements(self):
        with self.assertRaises(SQLValidationError):
            validate_sql(
                "SELECT * FROM products; DELETE FROM products",
                allowed_tables={"products"},
            )

    def test_rejects_unknown_table(self):
        with self.assertRaises(SQLValidationError):
            validate_sql("SELECT * FROM secrets", allowed_tables={"products"})

    def test_adds_limit_when_missing(self):
        sanitized = validate_sql(
            "SELECT * FROM products", allowed_tables={"products"}
        )
        self.assertIn("LIMIT 100", sanitized.upper())

    def test_fenced_sql_is_cleaned_then_validated(self):
        sanitized = validate_sql(
            "```sql\nSELECT * FROM products\n```", allowed_tables={"products"}
        )
        self.assertIn("SELECT", sanitized.upper())
        self.assertIn("LIMIT 100", sanitized.upper())

    def test_caps_oversized_limit(self):
        sanitized = validate_sql(
            "SELECT * FROM products LIMIT 5000", allowed_tables={"products"}
        )
        self.assertIn("LIMIT 100", sanitized.upper())

class RunSqlReadonlyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = make_db(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_select_returns_capped_rows(self):
        result = run_sql_readonly(
            "SELECT * FROM products LIMIT 5000", db_path=self.db_path
        )
        self.assertEqual(result["row_count"], 100)
        self.assertEqual(result["columns"], ["id", "name", "price"])

    def test_delete_is_rejected_and_data_unchanged(self):
        with self.assertRaises(SQLValidationError):
            run_sql_readonly("DELETE FROM products", db_path=self.db_path)
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        conn.close()
        self.assertEqual(count, 150)
if __name__ == "__main__":
    unittest.main()
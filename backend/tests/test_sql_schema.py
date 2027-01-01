from __future__ import annotations

import unittest
from pathlib import Path

MIGRATION_PATH = Path(__file__).resolve().parent.parent / "migrations" / "0001_initial_schema.sql"
SEED_PATH = Path(__file__).resolve().parent.parent / "migrations" / "0002_dev_seed.sql"

REQUIRED_TABLES = (
    "users",
    "dance_styles",
    "instructors",
    "courses",
    "chapters",
    "lessons",
    "lesson_assets",
    "orders",
    "payment_receipts",
    "enrollments",
    "lesson_progress",
    "app_settings",
    "notification_events",
    "bot_sessions",
)


class TestSqlSchemaMigration(unittest.TestCase):
    def test_contains_all_tables_irr_constraints_unique_index_and_vault_fields(self) -> None:
        sql = MIGRATION_PATH.read_text(encoding="utf-8")
        for table in REQUIRED_TABLES:
            self.assertIn(f"CREATE TABLE IF NOT EXISTS {table}", sql)

        self.assertIn("uniq_active_order_per_student_course", sql)
        self.assertIn("WHERE status IN ('PENDING_PAYMENT', 'PENDING_REVIEW', 'APPROVED')", sql)
        self.assertIn("price_irr       BIGINT NOT NULL CHECK (price_irr >= 0)", sql)
        self.assertIn("amount_irr          BIGINT NOT NULL CHECK (amount_irr >= 0)", sql)
        self.assertIn("currency = 'IRR'", sql)
        self.assertIn("telegram_file_id", sql)
        self.assertIn("vault_channel_id", sql)
        self.assertIn("vault_message_id", sql)
        ddl_only = "\n".join(
            line for line in sql.splitlines() if not line.lstrip().startswith("--")
        )
        self.assertNotIn("TOMAN", ddl_only.upper())
        self.assertNotIn("IRT", ddl_only.upper())
        self.assertNotIn("FLOAT", ddl_only.upper())

    def test_dev_seed_contains_no_real_bank_card_or_bot_token(self) -> None:
        import re

        seed = SEED_PATH.read_text(encoding="utf-8")
        self.assertIn("0000000000000000", seed)
        self.assertIsNone(re.search(r"\d{8,12}:[A-Za-z0-9_-]{25,}", seed))
        self.assertNotIn("6037", seed)


if __name__ == "__main__":
    unittest.main()

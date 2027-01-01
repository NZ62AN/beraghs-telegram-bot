from __future__ import annotations

import unittest
from pathlib import Path

from beraghs.app.bootstrap import build_production_app
from beraghs.app.bot.http_telegram_gateway import TelegramBotApiClient
from beraghs.modules.catalog.application.ports import LessonAssetRecord
from beraghs.modules.learning.application.ports import SendProtectedAssetRequest

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class _RecordingTelegramClient(TelegramBotApiClient):
    def __init__(self) -> None:
        super().__init__(bot_token="000:dummy-token")
        self.recorded: list[tuple[str, dict]] = []

    async def call(self, method: str, payload: dict) -> dict:
        self.recorded.append((method, payload))
        return {"ok": True, "result": {"message_id": 777}}


class TestProductionAdapters(unittest.IsolatedAsyncioTestCase):
    def test_build_production_app_wires_all_ports(self) -> None:
        app = build_production_app(
            {
                "TELEGRAM_BOT_TOKEN": "000:dummy-token",
                "DATABASE_URL": "postgresql://beraghs:beraghs@localhost:5432/beraghs",
                "TELEGRAM_VAULT_CHANNEL_ID": "-1001234567890",
                "TELEGRAM_WEBHOOK_SECRET": "dummy-webhook-secret",
                "CRON_SECRET": "dummy-cron-secret",
                "ADMIN_TELEGRAM_IDS": "70001",
            }
        )
        self.assertEqual(app.env.TELEGRAM_VAULT_CHANNEL_ID, -1001234567890)
        self.assertIsNotNone(app.container.orders)
        self.assertIsNotNone(app.container.sessions)
        self.assertIsNotNone(app.container.media)

    def test_instructor_stats_sql_never_selects_revenue_or_pii(self) -> None:
        src = (
            BACKEND_ROOT
            / "beraghs"
            / "modules"
            / "analytics"
            / "infrastructure"
            / "postgres_analytics_store.py"
        ).read_text(encoding="utf-8")
        instructor_section = src.split("class PostgresAdminReportReadStore", 1)[0]
        # Ignore docstring line documenting what is excluded
        code_lines = "\n".join(
            line for line in instructor_section.splitlines() if "NEVER selects" not in line
        )
        for forbidden in ("amount_irr", "price_irr", "card_number", "username", "telegram_id", "first_name"):
            self.assertNotIn(forbidden, code_lines)

    async def test_telegram_vault_adapter_enforces_protect_content_true(self) -> None:
        client = _RecordingTelegramClient()
        asset = LessonAssetRecord(
            id="a1",
            lesson_id="l1",
            asset_type="VIDEO",
            title_fa="ویدیو",
            text_content=None,
            telegram_file_id="file-1",
            vault_channel_id=-1001234567890,
            vault_message_id=55,
            storage_key=None,
            duration_sec=300,
            sort_order=1,
        )
        msg_id = await client.deliver_protected_asset(
            SendProtectedAssetRequest(
                chat_id=50001,
                asset=asset,
                caption_html="<b>Test</b>",
                protect_content=True,
            )
        )
        self.assertEqual(msg_id, 777)
        self.assertEqual(client.recorded[0][0], "copyMessage")
        self.assertIs(client.recorded[0][1]["protect_content"], True)

    def test_multipart_document_payload_sanitizes_filename_and_encodes_fields(self) -> None:
        from beraghs.app.bot.http_telegram_gateway import build_multipart_document_payload

        content_type, body = build_multipart_document_payload(
            chat_id=50001,
            filename='bad\r\n"../report.xlsx',
            data=b"PK-fake-xlsx",
            caption_html="<b>Stats</b>",
            boundary="TESTBOUND",
        )
        self.assertEqual(content_type, "multipart/form-data; boundary=TESTBOUND")
        decoded = body.decode("utf-8", errors="replace")
        self.assertNotIn('\r\n"../', decoded)
        self.assertIn('filename="bad_.._report.xlsx"', decoded)
        self.assertIn('name="chat_id"\r\n\r\n50001', decoded)
        self.assertIn("PK-fake-xlsx", decoded)

    def test_report_row_builders_keep_instructor_count_only_and_admin_irr(self) -> None:
        from beraghs.modules.analytics.application.ports import (
            AdminCourseFinancialRow,
            AdminFinancialReportDTO,
            InstructorCourseSalesRow,
            InstructorStatsDTO,
        )
        from beraghs.modules.analytics.infrastructure.excel_report_exporter import (
            build_admin_report_rows,
            build_instructor_report_rows,
        )
        from beraghs.shared.kernel.money import create_money

        inst_rows = build_instructor_report_rows(
            InstructorStatsDTO(
                total_sales_count=4,
                unique_buying_students_count=3,
                by_course=(InstructorCourseSalesRow("c1", "Bachata", 4),),
                trend=(),
            )
        )
        flat_inst = str(inst_rows).lower()
        for forbidden in ("revenue", "price", "irr", "card", "phone", "telegram"):
            self.assertNotIn(forbidden, flat_inst)

        admin_rows = build_admin_report_rows(
            AdminFinancialReportDTO(
                total_sales_count=1,
                total_revenue=create_money(25_000_000),
                approved_count=1,
                rejected_count=0,
                by_course=(AdminCourseFinancialRow("c1", "Bachata", 1, create_money(25_000_000)),),
            )
        )
        self.assertIn("25,000,000 ریال", str(admin_rows))


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest

from beraghs.shared.config import create_test_container, parse_app_env
from beraghs.shared.fakes import FakeClock, FakeIdGenerator, FakeUnitOfWork
from beraghs.shared.kernel import (
    AccessDeniedError,
    BankCardSnapshot,
    DuplicateActiveOrderError,
    InvalidOrderTransitionError,
    ValidationError,
    add_money,
    create_money,
    format_order_number,
    format_rial,
    is_zero_money,
    parse_order_number,
    parse_telegram_id,
    validate_bank_card_snapshot,
)


class TestSharedKernel(unittest.TestCase):
    def test_enforces_non_negative_integer_irr_money(self) -> None:
        price = create_money(25_000_000)
        self.assertEqual(price.currency, "IRR")
        self.assertEqual(price.amount, 25_000_000)
        self.assertEqual(format_rial(price), "25,000,000 ریال")

        total = add_money(price, create_money("5000000"))
        self.assertEqual(total.amount, 30_000_000)
        self.assertTrue(is_zero_money(create_money(0)))

        with self.assertRaises(ValidationError):
            create_money(-1)
        with self.assertRaises(ValidationError):
            create_money(12.5)  # type: ignore[arg-type]
        with self.assertRaises(ValidationError):
            create_money("25,000")
        with self.assertRaises(ValidationError):
            create_money(True)  # type: ignore[arg-type]

    def test_formats_and_parses_order_number_and_telegram_id(self) -> None:
        order_num = format_order_number(1404, 142)
        self.assertEqual(order_num, "DA-1404-000142")
        self.assertEqual(parse_order_number("da-1404-000142"), "DA-1404-000142")
        with self.assertRaises(ValidationError):
            parse_order_number("INVALID-1")
        with self.assertRaises(ValidationError):
            format_order_number(2026, 1)
        with self.assertRaises(ValidationError):
            format_order_number(1404, 0)

        tg_id = parse_telegram_id("123456789012")
        self.assertEqual(tg_id, 123456789012)
        with self.assertRaises(ValidationError):
            parse_telegram_id(0)
        with self.assertRaises(ValidationError):
            parse_telegram_id("-42")

    def test_validates_bank_card_snapshot_and_domain_errors(self) -> None:
        card = validate_bank_card_snapshot(
            BankCardSnapshot(
                card_number="6037-9971-1234-5678",
                card_holder="  Test Academy  ",
                payment_note="  Include order code  ",
            )
        )
        self.assertEqual(card.card_number, "6037997112345678")
        self.assertEqual(card.card_holder, "Test Academy")
        with self.assertRaises(ValidationError):
            validate_bank_card_snapshot(BankCardSnapshot("1234", "A B", ""))

        self.assertEqual(DuplicateActiveOrderError("s1", "c1", "o1").code, "DUPLICATE_ACTIVE_ORDER")
        self.assertEqual(
            InvalidOrderTransitionError("o1", "APPROVED", "REJECT").code,
            "INVALID_ORDER_TRANSITION",
        )
        self.assertEqual(AccessDeniedError("NOT_ENROLLED").code, "ACCESS_DENIED")


class TestSharedFakesAndDI(unittest.IsolatedAsyncioTestCase):
    def test_fake_clock_and_id_generator(self) -> None:
        clock = FakeClock("2026-01-01T00:00:00+00:00")
        clock.advance_days(2)
        clock.advance_minutes(30)
        self.assertEqual(clock.now().isoformat(), "2026-01-03T00:30:00+00:00")

        ids = FakeIdGenerator()
        self.assertEqual(ids.next_uuid(), "00000000-0000-4000-8000-000000000001")
        self.assertEqual(ids.next_uuid(), "00000000-0000-4000-8000-000000000002")
        self.assertEqual(ids.next_order_number(1404, 7), "DA-1404-000007")

    async def test_fake_unit_of_work_rolls_back_and_commits(self) -> None:
        uow = FakeUnitOfWork()
        state = {"k1": "initial"}

        class _Hook:
            def snapshot(self):
                copy = dict(state)

                def _restore() -> None:
                    state.clear()
                    state.update(copy)

                return _restore

        uow.register(_Hook())

        async def _boom(_tx) -> None:
            state["k1"] = "mutated"
            raise RuntimeError("boom")

        with self.assertRaisesRegex(RuntimeError, "boom"):
            await uow.run(_boom)
        self.assertEqual(state["k1"], "initial")
        self.assertEqual(uow.rolled_back_count, 1)

        async def _ok(_tx) -> None:
            state["k1"] = "committed"

        await uow.run(_ok)
        self.assertEqual(state["k1"], "committed")
        self.assertEqual(uow.committed_count, 1)

    def test_validates_env_without_echoing_secrets_and_creates_isolated_containers(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            parse_app_env({"TELEGRAM_BOT_TOKEN": "super-secret-value"})
        self.assertNotIn("super-secret-value", str(ctx.exception))
        self.assertIn("DATABASE_URL", str(ctx.exception))

        parsed = parse_app_env(
            {
                "TELEGRAM_BOT_TOKEN": "123:test-token",
                "DATABASE_URL": "postgresql://beraghs:beraghs@localhost:5432/beraghs",
                "TELEGRAM_VAULT_CHANNEL_ID": "-1001234567890",
                "TELEGRAM_WEBHOOK_SECRET": "wh-secret",
                "CRON_SECRET": "cron-secret",
                "ADMIN_TELEGRAM_IDS": "111, 222",
            }
        )
        self.assertEqual(parsed.TELEGRAM_VAULT_CHANNEL_ID, -1001234567890)
        self.assertEqual(parsed.ADMIN_TELEGRAM_IDS, (111, 222))

        a = create_test_container()
        b = create_test_container()
        self.assertIsNot(a.clock, b.clock)
        with self.assertRaisesRegex(RuntimeError, 'port "orders" is not wired'):
            a.orders.find_by_id("o1")


if __name__ == "__main__":
    unittest.main()

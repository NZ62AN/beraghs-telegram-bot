# Phase 1 — TDD Red Round (Failing Tests + Fake Classes, No Mocks)

**Runs in parallel across 8 TDD agents right after `BRG-003` merges.**  
Write **only** failing tests, contract test suites (`test_contracts.py`), and `Fake*Repository` classes. Zero production logic.

| Ticket | Agent | Branch | Key Failing Assertions |
| :--- | :--- | :--- | :--- |
| **BRG-004** | Agent 1 (`identity`) | `test/BRG-004-identity` | Repeat `/start` creates exactly 1 `STUDENT` per `telegram_id`; role preserved on re-login; `test_contracts.py`. |
| **BRG-005** | Agent 2 (`catalog`) | `test/BRG-005-catalog` | Hides styles/instructors with 0 published courses; respects `sort_order`; paginates max 5 courses/page. |
| **BRG-006** | Agent 3 (`settings`) | `test/BRG-006-settings` | Dynamic bank card updates take effect immediately for new orders while preserving old order snapshots. |
| **BRG-007** | Agent 4 (`orders`) | `test/BRG-007-orders` | Blocks duplicate active orders; snapshots integer `IRR`; preserves rejected receipt attempts & reasons; requires non-empty reject reason; atomic approve tx. |
| **BRG-008** | Agent 5 (`enrollments`) | `test/BRG-008-enrollments` | Permanent ownership (no expiration); course-scoped; idempotent grant; revocation stores reason & timestamp. |
| **BRG-009** | Agent 6 (`learning`) | `test/BRG-009-learning` | `HIDDEN` overrides active buyers; `FREE_PREVIEW` allowed; progress `%` ignores hidden lessons; prev/next order; `protect_content: true` enforced. |
| **BRG-010** | Agent 7 (`analytics`) | `test/BRG-010-analytics` | `InstructorStatsDTO` contains strictly integer counts (no revenue/prices/PII); Admin financial totals use integer `IRR`. |
| **BRG-011** | Agent 8 (`notifications`) | `test/BRG-011-notifications` | Outbox enqueues inside approve/reject tx; retries on sender failure; never sends purchase alerts to Instructors. |

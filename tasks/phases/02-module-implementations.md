# Phase 2 — Parallel Module Implementation Round (TDD Green & Refactor)

**Runs in parallel across 8 module agents once each module's Stage 1 TDD PR merges.**  
Each agent edits **only its own directory** under `src/modules/<name>/`, passes every unit & contract test, and opens a PR for Lead review.

| Ticket | Agent | Branch | Exclusive Folder | Target |
| :--- | :--- | :--- | :--- | :--- |
| **BRG-012** | Agent 1 | `feat/BRG-012-identity` | `src/modules/identity/` | `AuthenticateTelegramUserUseCase` + `NeonUserRepository` |
| **BRG-013** | Agent 2 | `feat/BRG-013-catalog` | `src/modules/catalog/` | Styles, instructors, 5/page courses, chapters/lessons, visibility |
| **BRG-014** | Agent 3 | `feat/BRG-014-settings` | `src/modules/settings/` | Dynamic bank card & payment copy CRUD |
| **BRG-015** | Agent 4 | `feat/BRG-015-orders` | `src/modules/orders/` | Order state machine, receipts history, atomic approve/reject |
| **BRG-016** | Agent 5 | `feat/BRG-016-enrollments` | `src/modules/enrollments/` | Permanent ownership grant/reactivate & revocation |
| **BRG-017** | Agent 6 | `feat/BRG-017-learning` | `src/modules/learning/` | `LessonAccessPolicy`, progress `%`, `TelegramVaultMediaAdapter` |
| **BRG-018** | Agent 7 | `feat/BRG-018-analytics` | `src/modules/analytics/` | Count-only Instructor stats, Admin `IRR` reports, `.xlsx` & Vazirmatn PDF |
| **BRG-019** | Agent 8 | `feat/BRG-019-notifications` | `src/modules/notifications/` | Transactional outbox, retry logic, HTML-escaped Persian templates |

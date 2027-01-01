# CLAUDE.md — beraghs Engineering Constitution

## Project Summary
**beraghs** (برقص) is a luxury, multi-instructor dance education platform built on **Telegram** (Bot + Telegram Mini App) with three strict roles: **Student** (`هنرجو`), **Instructor** (`مربی` — analytics-only, NO revenue/PII), and **Super Admin** (`مدیر اصلی`).

Always read before making changes:
- `docs/PRD-beraghs-v1.md` — Source of truth for product scope, user flows, and business invariants.
- `docs/ARCHITECTURE-beraghs-v1.md` — Data model, API surface, security rules, and system design.
- `docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md` — Clean Architecture layers, SOLID rules, Design Patterns, and TDD Fake classes.
- `docs/README.md` — Latest Telegram Bot API 10.5 reference docs.

## Non-Negotiable Engineering Rules

### 1. Clean Architecture & Modularity
- Follow strict inward dependency flow: `delivery` → `infrastructure` → `application` → `domain`.
- Organize code as vertical modules under `src/modules/<module>/` (`identity`, `catalog`, `orders`, `enrollments`, `learning`, `analytics`, `notifications`, `settings`) plus `src/shared/`.
- **Never** import HTTP frameworks, ORM/DB clients, Telegram SDKs, S3 SDKs, or `Date.now()` inside `domain/` or `application/`.
- Use a single **Composition Root** for dependency injection — no hidden global singletons.

### 2. SOLID & Design Patterns
- One use case per business action (SRP).
- Depend on small, segregated **Ports** (`InstructorStatsReadPort`, `OrderRepositoryPort`, `MediaStoragePort`, `ClockPort`) (ISP + DIP).
- Enforce order status transitions through a **Domain State Machine**, not scattered `if` updates.
- Represent money as integer Toman (`IRT`) value objects (`Money`) — **never floats**.
- Wrap multi-table state changes (e.g., approve receipt → update order → grant enrollment → enqueue notification) inside a **Unit of Work** transaction.

### 3. Strict TDD with Fake Classes (NO Mocks)
- Write tests **first** (**Red → Green → Refactor**).
- Use lightweight in-memory **Fake classes** implementing ports (`FakeOrderRepository`, `FakeEnrollmentRepository`, `FakeClock`, `FakeMediaStorage`, `FakeNotificationOutbox`).
- **Do not use mock libraries** (`vi.fn()`, `jest.mock()`) to spy on repository or domain internals — assert observable state and domain outcomes instead.
- Back every repository port with a shared contract test suite run against both the Fake and the real database adapter.

### 4. Critical Product & Security Invariants
- **Instructor isolation:** Instructor analytics queries and DTOs must **never** select or return payment amounts, prices, card numbers, receipt info, `telegram_id`, usernames, or buyer names.
- **No hardcoded secrets or bank cards:** Read bot tokens/secrets from `process.env`; read bank card number & account holder strictly from `system_settings`.
- **Order & receipt history:** Never overwrite previous receipts; store each upload as a new `payment_receipts` attempt preserving rejection reasons.
- **Visibility enforcement:** Enforce `FREE_PREVIEW` / `PAID_ONLY` / `HIDDEN` strictly **server-side** before issuing short-lived signed media URLs. `HIDDEN` hides content even from existing buyers.
- **Auth verification:** Always verify Telegram Mini App `initData` HMAC-SHA256 and webhook `X-Telegram-Bot-Api-Secret-Token`.
- **Respect v1 exclusions:** Do not add online payment gateways, promo codes, referrals, device limits, course transfers, or instructor content editing.
- **Visual design:** Charcoal black (`#111214`) + matte gold (`#C8A45D`), RTL Persian paired with English style/course names, Jalali dates, Toman (`IRT`) formatting, Back & Home navigation.
- **Bot API 10.5 note:** `getMe` returns `BotFullInfo` (split from `User`).

## Workflow Reminders
- Keep edits scoped to the requested module and verify changes with unit tests, type-check, and build before finishing.
- Never commit `.env`, bot tokens, or real bank card numbers.
- Update `docs/PRD-beraghs-v1.md` or `docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md` if an agreed architectural decision changes.

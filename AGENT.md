# AGENT.md — beraghs AI Agent Guide

This file defines how any coding agent should plan, design, test, and modify the **beraghs** (برقص) repository.

## Required Reading Before Editing
1. `docs/PRD-beraghs-v1.md` — Product specification, roles, student flow, UI specs, and v1 boundaries.
2. `docs/ARCHITECTURE-beraghs-v1.md` — System diagram, database schema, API routes, RBAC, and security.
3. `docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md` — Clean Architecture layers, SOLID mapping, Design Patterns, and Fake-based TDD guide.
4. `CLAUDE.md` — Condensed non-negotiable engineering rules.
5. `docs/README.md` — Official Telegram Bot API 10.5 reference collection.

## Architecture Contract
- **Bounded modules:** `identity`, `catalog`, `orders`, `enrollments`, `learning`, `analytics`, `notifications`, `settings`.
- **Strict layer direction:** `delivery` → `infrastructure` → `application` → `domain`.
- **Core patterns:** Repository, Unit of Work, State Machine (`orders`), Value Objects (`Money` in integer `IRT`, `OrderNumber`, `TelegramId`), Policy/Specification (`LessonAccessPolicy`), Strategy (`MediaStoragePort`, `ReportExporterPort`), Transactional Outbox (`notification_events`), Composition Root DI.

## Testing Contract (TDD + Fakes)
- Always follow **Red → Green → Refactor**.
- Build and reuse **Fake classes** for every port (`Fake*Repository`, `FakeClock`, `FakeIdGenerator`, `FakeMediaStorage`, `FakeNotificationOutbox`).
- Avoid mocking frameworks for internal domain/application boundaries; assert observable outcomes (returned DTOs, stored state, queued domain events, thrown domain errors).
- Run contract tests against both Fake and real database repositories once persistence is wired.

## Domain & Security Guardrails
- Only **3 roles**: `STUDENT`, `INSTRUCTOR`, `ADMIN`.
- **Instructor endpoints** return **counts only** (zero currency/revenue, zero buyer PII).
- **Zero-form auth** keyed uniquely by `telegram_id` → defaults to `STUDENT`.
- **Card-to-card payments only** in v1; card info comes from `system_settings` and is snapshotted onto each order.
- **No duplicate purchase** or duplicate active order (`PENDING_PAYMENT` / `PENDING_REVIEW` / `APPROVED`) for the same `(student_id, course_id)`.
- **Receipt history is append-only** (`payment_receipts` with `attempt_no` and `rejection_reason`).
- **Permanent ownership** once approved; new lessons are free for existing buyers; `HIDDEN` overrides access for everyone including buyers.
- **Media URLs** are private & short-lived signed URLs issued only after server-side policy verification.
- **Display rules:** Persian RTL UI with English style/course names, charcoal & matte-gold palette, Toman (`IRT`), Jalali dates, max 5 courses/page on instructor course lists, no level filter in v1.
- **Scope discipline:** Do not introduce out-of-scope v1 features (online gateways, promo codes, referrals, device limits, transfers, instructor content editing, auto-expiration).

## Definition of Done
1. Failing TDD test added first using Fake classes, then made green.
2. No inward layer imports an outer layer framework/SDK.
3. All role checks & visibility rules enforced on the server (never UI-only).
4. Relevant docs updated when contracts or schemas change.
5. Tests, type-check/lint, and build pass cleanly.

# Phase 4 — Code Review, Local Postgres Docker, E2E & UAT (`BRG-022` to `BRG-024`)

## BRG-022 — Local Docker PostgreSQL Migrations & Contract Tests
- **Owner:** Lead Architect · **Branch:** `test/BRG-022-postgres-contracts`
- **Steps:**
  1. Start local DB: `docker compose up -d postgres` *(on Docker-capable dev machine)*
  2. Apply all 12 tables from `docs/PRD-beraghs-v1.md` §11 (including `uniq_active_order_per_student_course` partial unique index and `currency = 'IRR'`)
  3. Run every `test_contracts.py` suite against both **Fake** repositories and **real PostgreSQL**

## BRG-023 — Local End-to-End (E2E) Bot Journey Suite
- **Owner:** Agent 10 (`tests/e2e/`) · **Branch:** `test/BRG-023-e2e-flows`
- **Required Scenarios:**
  1. `/start` zero-form auth (no duplicate user on repeat)
  2. Browse Style → Instructor → Courses (max 5/page) → Course Details
  3. Buy Course (`IRR` snapshot + dynamic card) → Duplicate order blocked
  4. Send receipt photo → `PENDING_REVIEW` → Reject with reason → Resubmit #2 (history preserved)
  5. Admin Approve → Atomic enrollment + `PAYMENT_APPROVED` outbox event
  6. My Courses (`%` bar) → Lesson delivered with `protect_content: true` → Toggle Complete
  7. Admin sets lesson `HIDDEN` → Blocked immediately even for buyer
  8. `/instructor` returns integer counts only (zero revenue, zero buyer PII)

## BRG-024 — UAT Sign-Off & Neon/Vercel Readiness
- **Owner:** Lead Architect · **Branch:** `chore/BRG-024-uat-signoff`
- **Checklist:**
  - Every agent PR reviewed, passed, and merged (no skipped review failures)
  - All local unit, contract, and E2E tests green
  - Rotate temporary `@BotFather` bot token before adding production secret in Vercel
  - Verify regional latency/reachability for Vercel, Neon, and Telegram
  - Ready to wire Neon `DATABASE_URL` and deploy v1 to Vercel

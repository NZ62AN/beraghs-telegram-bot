# beraghs v1 — UAT & Neon / Vercel Launch Readiness Checklist (`BRG-024`)

## 1. Local Environment (Python 3.13 + `uv` + Docker Postgres 16)
- [ ] Install Python 3.13 & `uv` locally, then run:
  ```bash
  cd backend
  uv sync
  uv run pytest
  uv run mypy beraghs
  uv run ruff check beraghs tests
  ```
- [ ] Start local PostgreSQL 16 and apply schema + dev seed:
  ```bash
  docker compose up -d postgres
  psql postgresql://beraghs:beraghs@localhost:5432/beraghs -f backend/migrations/0001_initial_schema.sql
  psql postgresql://beraghs:beraghs@localhost:5432/beraghs -f backend/migrations/0002_dev_seed.sql
  ```
- [ ] Confirm unique partial index rejects a second active order for the same `(student_id, course_id)` and allows a new order once the first is `REJECTED`.
- [ ] Run `test_contracts.py` against real PostgreSQL repository adapters once wired (`BRG-022`).

## 2. Security & Secrets Before Production Deploy
- [ ] **Rotate the temporary `@BotFather` token** (`/revoke`) that was pasted earlier during setup — never reuse it in production.
- [ ] Set all required environment variables in **Vercel** (names only; never commit values):
  - `TELEGRAM_BOT_TOKEN`
  - `DATABASE_URL` (Neon Serverless PostgreSQL pooled connection string)
  - `TELEGRAM_VAULT_CHANNEL_ID` (private channel numeric ID starting with `-100...`)
  - `TELEGRAM_WEBHOOK_SECRET` (random 32+ char string for `X-Telegram-Bot-Api-Secret-Token`)
  - `CRON_SECRET` (random 32+ char string for `Authorization: Bearer`)
  - `ADMIN_TELEGRAM_IDS` (comma-separated numeric Telegram user IDs)
- [ ] Set bank card number, holder name, and payment note strictly through the `/admin` settings flow (stored in `app_settings`, never hardcoded).

## 3. Manual Telegram Bot UAT Scenarios
- [ ] `/start` creates exactly 1 `STUDENT` record with zero forms; repeat `/start` reuses the same account and preserves role.
- [ ] Styles & instructors with `0` published courses stay hidden; instructor course list caps at **5 courses/page**.
- [ ] Creating an order snapshots **integer `IRR` (ریال)** price and current bank card; updating the card later does not alter older orders.
- [ ] Uploading receipt photo #1 gives `✅` reaction; admin rejecting requires a non-empty reason; resubmitting photo #2 preserves full attempt history.
- [ ] Admin approving atomically sets `APPROVED`, grants permanent enrollment (`ACTIVE`, no expiry), and queues `PAYMENT_APPROVED` outbox notification.
- [ ] Course video is delivered from the private Telegram Vault channel with `protect_content=True`. *(Honest caveat: official mobile clients block screenshots/saving/forwarding; desktop/web and external cameras cannot be 100% blocked.)*
- [ ] Marking a lesson `HIDDEN` immediately blocks access even for active buyers and excludes it from progress `%`.
- [ ] `/instructor` and its Excel/PDF exports show strictly **integer counts only** — zero prices, zero revenue, zero buyer PII, zero purchase alerts.
- [ ] `GET /api/cron/notifications` rejects missing/invalid `Bearer` token (`401`) and dispatches pending outbox messages when authorized (`200`).
- [ ] `GET /api/health` returns `{"ok": true, "service": "beraghs-bot"}` with zero secrets or PII.

## 4. Regional Reachability & Launch Gate
- [ ] Verify latency/reachability between Telegram servers, Vercel deployment region, and Neon database region.
- [ ] Run `setWebhook` pointing to `https://<vercel-domain>/api/bot/webhook` with `secret_token=${TELEGRAM_WEBHOOK_SECRET}`.
- [ ] Schedule cron call to `GET /api/cron/notifications` (Vercel Cron or Upstash QStash) and confirm retry on transient errors.

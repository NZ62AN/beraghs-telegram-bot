# beraghs Backend (Python 3.13 + `uv`)

Multi-instructor dance education platform delivered as a **chat-only Telegram Bot** (`protect_content=True`, integer **Iranian Rial `IRR`** currency, zero Mini App).

## Local Setup & Tests

```bash
cd backend
uv sync
uv run pytest
uv run mypy beraghs
uv run ruff check beraghs tests
```

Zero-install fallback using Python stdlib `unittest`:

```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
```

## Local PostgreSQL 16 (Docker)

```bash
docker compose up -d postgres
psql postgresql://beraghs:beraghs@localhost:5432/beraghs -f backend/migrations/0001_initial_schema.sql
psql postgresql://beraghs:beraghs@localhost:5432/beraghs -f backend/migrations/0002_dev_seed.sql
```

## Environment Variables (Vercel / `.env`)

Never commit secrets. Configure these variable names in Vercel:

- `TELEGRAM_BOT_TOKEN` — rotate via `@BotFather` (`/revoke`) before production launch
- `DATABASE_URL` — Neon Serverless PostgreSQL connection string (`postgresql://...`)
- `TELEGRAM_VAULT_CHANNEL_ID` — private vault channel ID (`-100...`)
- `TELEGRAM_WEBHOOK_SECRET` — secret checked against `X-Telegram-Bot-Api-Secret-Token`
- `CRON_SECRET` — bearer token checked on `GET /api/cron/notifications`
- `ADMIN_TELEGRAM_IDS` — comma-separated admin Telegram user IDs
- `VAZIRMATN_FONT_PATH` *(optional)* — path to `Vazirmatn-Regular.ttf` for Persian PDF shaping

## Routes (`backend/vercel.json`)

- `POST /api/bot/webhook` → `backend/api/webhook.py`
- `GET /api/cron/notifications` → `backend/api/cron/notifications.py`
- `GET /api/health` → `backend/api/health.py`

See `../docs/UAT-AND-LAUNCH-CHECKLIST.md` for the full launch gate checklist.

# Phase 3 — Chat-Only Bot API 10.5 Delivery & Cron (`BRG-020` to `BRG-021`)

## BRG-020 — Chat-Only Telegram Bot Handlers
- **Agent:** Agent 9 (`src/app/bot/`) · **Branch:** `feat/BRG-020-telegram-bot`
- **Acceptance Criteria:**
  - Constant-time `X-Telegram-Bot-Api-Secret-Token` validation on `POST /api/bot/webhook`
  - Persists `bot_sessions` (`last_menu_message_id`, `awaiting_receipt_order_id`, `awaiting_reject_order_id`, `last_topic_thread_id`)
  - Single-message in-place editing (`editMessageMedia` / `editMessageText`)
  - Bot API 10.x UX: `InlineKeyboardButton.style` (`primary` / `success` / `danger`), `copy_text` for card & integer `IRR` amount, `<blockquote expandable>`, `sendChatAction`, `setMessageReaction` (`✅`), `message_effect_id` burst, `has_topic_sidebar`, `<tg-spoiler>`, `RichMessage` tables
  - Complete `/start` (11 student views), `/instructor` (count-only), `/admin` (receipt queue, visibility, bank card editor, exports)
  - `protect_content: true` enforced on every paid message/asset

## BRG-021 — Outbox Retry Cron & Health Endpoint
- **Agent:** Agent 10 (`src/app/cron/`) · **Branch:** `feat/BRG-021-cron-outbox`
- **Acceptance Criteria:**
  - `GET /api/cron/notifications` protected by `Authorization: Bearer ${CRON_SECRET}`
  - Dispatches pending `notification_events` rows safely without crashing on transient Telegram errors
  - `GET /api/health` returns minimal JSON readiness probe (no secrets or PII)

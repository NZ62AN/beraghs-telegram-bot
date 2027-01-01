# beraghs — Backend, Database & Storage Decisions (ADR Log)

> **Project:** beraghs (برقص) · **Last Updated:** December 30, 2026  
> **Companion docs:** [PRD-beraghs-v1.md](./PRD-beraghs-v1.md) · [ARCHITECTURE-beraghs-v1.md](./ARCHITECTURE-beraghs-v1.md) · [DESIGN-PATTERNS-AND-ARCHITECTURE.md](./DESIGN-PATTERNS-AND-ARCHITECTURE.md)

---

## Decision Summary

| Area | Decision | Status | Primary Reason |
| :--- | :--- | :--- | :--- |
| **Delivery Interface (v1)** | **Chat-Only Telegram Bot (Inline Keyboards, No Mini App)** | **Confirmed** | Faster v1 launch + strongest native `protect_content: true` anti-save/anti-screenshot support |
| **Backend Hosting** | **Vercel (Fluid Compute)** | **Confirmed** | Zero-ops scaling, native Telegram Webhook fit, fast deployments |
| **Database** | **Neon (Serverless PostgreSQL)** | **Confirmed** | True Postgres transactions & partial unique indexes, built-in pooling, zero-pause free tier, branching |
| **Lesson Video Storage (v1)** | **Private Telegram Vault Channel (`file_id` + `protect_content: true`)** | **Confirmed** | $0/mo storage & bandwidth, supports videos up to 2 GB (4 GB Premium), native Telegram playback |
| **Future v2 Upgrades** | **Telegram Mini App + S3-compatible storage (R2 / ArvanCloud S3)** | Planned Option | Swappable behind Delivery Adapters & `MediaStoragePort` without rewriting business logic |
| **Receipt Photo Storage** | Telegram `file_id` (admin-proxied, <20 MB) vs. tiny private bucket | **Pending** | To be finalized before coding |
| **Runtime / ORM / Test Runner** | Recommended: Python 3.13 (uv) + `aiogram` v3 + SQLAlchemy 2 + psycopg v3 + unittest / pytest | **Pending** | To be finalized before coding |
| **Notification Retry Trigger** | Vercel Cron vs. Upstash QStash | **Pending** | To be finalized before coding |
| **Admin Receipt Telegram Alert** | Ping Super Admin on new `PENDING_REVIEW` receipt? | **Pending** | To be finalized before coding |

---

## ADR-001: Backend Hosting — Vercel (Fluid Compute)

- **Status:** Confirmed (`2026-12-30`)
- **Decision:** Host the REST API, Telegram Bot Webhook, and Telegram Mini App on **Vercel** using **Fluid Compute**.

### Capacity Expectations
*(Assuming videos and large uploads never pass through Vercel functions.)*
- **Registered users:** **50,000 – 500,000+**
- **Daily active users (DAU):** Comfortably **5,000 – 20,000+ DAU** on Vercel Pro baseline before modest overages
- **Concurrent requests:** Hundreds to **1,000+** simultaneous API/webhook hits via Fluid Compute shared concurrency
- **Max execution duration:** 300s (Hobby) / 800s (Pro)

### Mandatory Design Constraints on Vercel
1. **Launch posture & commercial licensing:** Starting on **Vercel** for v1 with zero users so we can get running fast; once real users and paid volume arrive, move to a dedicated server/VPS (or upgrade to **Vercel Pro**).
2. **Webhook mode only:** Long polling (`getUpdates`) is not supported in serverless environments. Run Telegram in **Webhook mode** and validate `X-Telegram-Bot-Api-Secret-Token` on every incoming `POST`.
3. **4.5 MB request body limit:** Never upload large videos or large PDFs through Vercel API routes.
4. **Pooled database connections:** Always use Neon's **pooled** connection string (PgBouncer) to avoid exhausting Postgres connections during traffic spikes.
5. **Lightweight PDF exports:** Avoid heavy headless Chromium/Playwright bundles on serverless; use a lightweight font-embedded library (with Vazirmatn font for Persian RTL) or offload heavy export jobs.
6. **No in-process background loops:** Use a DB outbox table (`notification_events`) triggered by **Vercel Cron** or **Upstash QStash** for reliable message retries.

### Alternatives Considered
- **Fixed-price VPS (Docker + Coolify):** Better predictable bandwidth pricing, no 4.5 MB limit, and always-on workers (`pg-boss`), but requires server operations. Can be revisited later without rewriting business rules thanks to Clean Architecture.

---

## ADR-002: Database — Neon (Serverless PostgreSQL)

- **Status:** Confirmed (`2026-12-30`)
- **Decision:** Use **Neon (Serverless PostgreSQL)** as the primary relational database.

### Why PostgreSQL Over NoSQL (Firestore / MongoDB)
- **Partial unique indexes:** Enforces `uniq_active_order_per_student_course` across `PENDING_PAYMENT`, `PENDING_REVIEW`, and `APPROVED` orders at the database level.
- **Atomic multi-table transactions:** Approving a receipt atomically updates `payment_receipts`, flips `orders.status` to `APPROVED`, activates permanent `enrollments`, and enqueues `notification_events`.
- **Strict reporting queries:** Aggregated daily/weekly/monthly trend buckets and integer-only instructor analytics (structurally excluding revenue and buyer PII).
- **Integer money:** Stores prices/snapshots as `BIGINT` Rial (`IRR`) — never floating point.

### Why Neon Specifically
- **Free tier (great for MVP):** 0.5–1 GB storage/project, ~100 compute-hours/month, up to 100 projects; scales to zero after 5 minutes idle and **never permanently pauses** on inactivity.
- **Paid path:** Usage-based pay-as-you-go with no forced $25/mo base minimum.
- **Vercel synergy:** Native Vercel integration, built-in **PgBouncer pooled connection string**, and serverless HTTP/WebSocket drivers.
- **TDD & CI synergy:** Git-style **database branching** isolates preview deployments and repository contract tests.

### Alternatives Compared
- **Supabase:** Strong all-in-one Postgres + Storage, but free tier **pauses after 7 days idle**, Pro starts at flat $25/mo, and built-in Auth/BaaS isn't needed with Telegram `initData`.
- **Prisma Postgres:** Tight Prisma coupling, ~200k ops/mo cap on free tier.
- **Turso (SQLite/libSQL):** Generous free tier (5 GB), but not PostgreSQL (requires SQL/constraint refactoring).
- **Aiven:** Limited sandbox tier, powers down when idle.
- **CockroachDB:** Permanent free serverless tier closed to new clusters.

---

## ADR-003: Lesson Video Storage (v1) — Private Telegram Vault Channel (`file_id`)

- **Status:** Confirmed for v1 (`2026-12-30`)
- **Decision:** Store master lesson videos in a **private Telegram vault channel** (Admin uploads directly via Telegram client) and deliver them to authorized students via **`sendVideo` / `copyMessage` using `file_id`** with **`protect_content: true`**.

### How Large Videos (>50 MB, up to 2 GB) Work
- The **50 MB** Bot API limit only restricts *bots uploading new binary files* through `api.telegram.org`.
- Regular Telegram users can upload videos up to **2 GB** (or **4 GB** with Telegram Premium) directly into the private vault channel where the bot is an Administrator.
- Reusing **`file_id`** (or `copyMessage`) references Telegram's servers directly — **no size cap**, **zero Vercel bandwidth**, and **$0/mo storage cost**.
- **`protect_content: true`** blocks native forwarding, saving, and downloading inside official Telegram clients.

### Required Database Fields per Video Asset
Always store **all three** references for portability and recovery:
- `telegram_file_id` *(bound to the current bot token)*
- `vault_channel_id` *(private channel ID)*
- `vault_message_id` *(message ID inside the vault channel — enables re-indexing or migration if bot token ever changes)*

### Accepted v1 Trade-Offs
1. **Bot-chat playback (not embedded Mini App `<video>`):** Files > **20 MB** cannot be fetched as streaming URLs from the public Bot API. Students tap **Play Lesson** inside the charcoal/gold Mini App, and the bot delivers the protected video message straight into chat with `درس قبلی` / `درس بعدی` inline buttons.
2. **48-hour deletion limit on `HIDDEN` / revoked lessons:** Bots can only `deleteMessage` within **48 hours** of sending. After 48 hours, already-delivered messages stay in the student's chat (though `protect_content: true` keeps them unforwardable/unsavable and *new* requests are immediately blocked).
3. **Bot-token binding:** `file_id` values only work with the bot that received them.
4. **External master backups required:** Always keep offline master copies of all instructor videos outside Telegram.

### Upgrade Path (Zero Business-Logic Rewrite)
Because video delivery lives behind **`MediaStoragePort`** (Strategy pattern):
- **v1 adapter:** `TelegramVaultMediaAdapter` (`$0/mo`)
- **v2 optional adapter:** `S3SignedUrlMediaAdapter` (**Cloudflare R2** for zero egress fees, or **ArvanCloud S3** for lower latency inside Iran) if embedded Mini App video playback or instant post-48h revocation becomes mandatory.

---

## ADR-004: Delivery Interface (v1) — Chat-Only Telegram Bot (No Mini App)

- **Status:** Confirmed for v1 (`2026-12-30`)
- **Decision:** Build **beraghs v1** strictly as a **chat-only Telegram Bot** driven by **inline keyboards** (`callback_data`), deep links, and conversational step prompts. **Do NOT build a Telegram Mini App (HTML/WebApp) in v1.**

### Primary Reason: Content Protection (`protect_content: true`)
- Every paid message, video, audio file, image, PDF, and exercise prompt sent by the bot passes **`protect_content: true`**.
- **What this enforces:** Disables forwarding, saving to gallery, and copying on official Telegram clients — and blocks OS-level screenshots/screen recording on **official Telegram mobile apps (iOS & Android)**.
- **Honest security caveat:** No web or Telegram app can guarantee 100% screenshot prevention on every desktop/browser setup or against an external camera, so `protect_content: true` is treated as strong deterrence alongside server-side access checks.

### Chat-Only UX Patterns for All 3 Roles
- **Student (`هنرجو`):** Single-screen feel using `editMessageText` / `editMessageCaption` / `editMessageMedia` with inline keyboard menus (Home → Styles → Instructors → Courses [max 5/page] → Details → Checkout → My Courses → Chapters → Lesson delivery with `درس قبلی` / `درس بعدی` buttons → Purchase History → Profile). Sending a bank transfer receipt photo happens naturally in the same chat.
- **Instructor (`مربی`):** `/instructor` opens count-only inline menus (total sales count, unique buyers count, per-course counts, Daily/Weekly/Monthly/Custom range picker, plus on-demand Excel `.xlsx` / PDF sent as chat documents). **Zero revenue, zero buyer PII.**
- **Super Admin (`مدیر اصلی`):** `/admin` opens receipt review queue (photo + caption + inline `success` **`تأیید`** / `danger` **`رد با علت`** buttons), catalog visibility toggles, dynamic bank card editor, and Excel/PDF financial report exports.

### Latest Telegram Bot API UX Features Adopted (No Mini App)
- **In-place morphing (`editMessageMedia` / `editMessageText`):** Edits one pinned menu message instead of flooding chat history.
- **Colored inline buttons (`style`):** `"primary"` (blue), `"success"` (green), and `"danger"` (red) for clear action hierarchy, plus optional `icon_custom_emoji_id`.
- **One-tap copy (`copy_text`):** Copies the bank card number and exact Rial amount to clipboard with Telegram's native confirmation toast.
- **Collapsible text (`<blockquote expandable>`):** Keeps syllabus chapters and payment rules compact until tapped.
- **Presence & feedback (`sendChatAction` + `setMessageReaction` + `answerCallbackQuery`):** Shows `typing…` / `uploading video…` headers and stamps an instant `✅` reaction onto uploaded receipt photos.
- **Celebrations (`message_effect_id`):** Plays animated burst effects when an order is approved or a course reaches 100% completion.
- **Private-chat topics (`setMySettings` → `has_topic_sidebar`, Bot API 10.5):** Separates browsing (`فروشگاه دوره‌ها`), owned lessons (`دوره‌های من`), and orders (`سفارش‌ها`) cleanly inside one bot.
- **Tables & hints (`RichMessage` Bot API 10.3 + `<tg-spoiler>`):** Compact tables for order history/instructor stats and tap-to-reveal practice cues inside lessons.

### Clean Architecture Advantage
- Zero changes to `domain/` or `application/` use cases. A luxury charcoal/gold **Telegram Mini App** can be plugged in later as a **v2 Delivery Adapter** without rewriting rules, DB schema, or Fake-based TDD tests.

---

## Required Environment Variable Names (No Secrets Committed)

```text
TELEGRAM_BOT_TOKEN=              # From @BotFather (server-only)
TELEGRAM_WEBHOOK_SECRET=         # Random string for X-Telegram-Bot-Api-Secret-Token
TELEGRAM_VAULT_CHANNEL_ID=       # Private Telegram channel ID holding master videos
DATABASE_URL=                    # Neon POOLED connection string (PgBouncer) for Vercel runtime
DATABASE_URL_DIRECT=             # Neon DIRECT connection string for schema migrations only
SESSION_SECRET=                  # Server-side signing secret for Mini App sessions
CRON_SECRET=                     # Protects notification retry endpoint (if using Vercel Cron)
```
*(Bank card number and account holder name are **NOT** env vars — they live dynamically in `system_settings` inside Neon.)*

---

## Open Decisions Still Pending Before Coding

1. **Language, ORM & Test Runner:** Confirm **Python 3.13 (uv) + `aiogram` v3 + SQLAlchemy 2 + psycopg v3 + unittest / pytest** (with Fake classes, no mocks).
2. **Receipt Photo Storage:** Store receipt images as Telegram `file_id` (Admin-only proxy route for files < 20 MB) **vs.** small private S3/R2/Vercel Blob bucket.
3. **Notification Retry Trigger:** **Vercel Cron** vs. **Upstash QStash**.
4. **Admin Receipt Alert:** Send Super Admin a Telegram message when a new receipt enters `PENDING_REVIEW`?
5. **Regional Access Check:** Verify reachability/latency of **Vercel**, **Neon**, and **Telegram** for your primary student audience before full launch.
6. **`AGENT.md` Expansion:** Still paused awaiting explicit user approval.

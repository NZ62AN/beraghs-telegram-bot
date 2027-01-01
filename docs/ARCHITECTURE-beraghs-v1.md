# beraghs — System Architecture & Technical Design (v1.0)

> Companion to [PRD-beraghs-v1.md](./PRD-beraghs-v1.md).  
> Incorporates latest Telegram platform patterns from [Bot API 10.5](./05-bot-api-changelog-2025-2026.md) and [Mini Apps / Webhooks docs](./02-updates-webhooks-polling.md).

---

## 1. Confirmed High-Level Architecture (v1 — Chat-Only Bot)

Version 1 runs strictly as a **chat-only Telegram Bot** driven by inline keyboards (`callback_data`) with **`protect_content: true`** on all paid content to block forwarding, saving, copying, and official mobile app screenshots — **no Telegram Mini App (HTML/WebApp) in v1**.

```text
┌────────────────────────────────────────────────────────────────────────┐
│                           TELEGRAM PLATFORM                            │
│  ┌────────────────────────────────┐    ┌────────────────────────────┐  │
│  │  Chat-Only Telegram Bot        │    │  Private Vault Channel     │  │
│  │  • Inline keyboards (all menus)│    │  • Admin uploads videos    │  │
│  │  • Zero-form Telegram ID auth  │    │    up to 2 GB (4 GB Prem.) │  │
│  │  • Receipt photo uploads       │    │  • Stores `file_id` +      │  │
│  │  • Protected lessons & videos  │    │    (channel_id, msg_id)    │  │
│  │    (protect_content: true)     │    │  • $0 storage / bandwidth  │  │
│  │  • Student / Instructor / Admin│    └─────────────┬──────────────┘  │
│  │    inline flows & Excel/PDF    │                  │                 │
│  └──────────────┬─────────────────┘                  │                 │
└─────────────────┼────────────────────────────────────┼─────────────────┘
                  │ HTTPS Webhook                      │ sendVideo /
                  │ (X-Telegram-Bot-Api-Secret-Token)  │ copyMessage
                  ▼                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                 VERCEL (Fluid Compute Serverless API)                  │
│  ┌─────────────────┐ ┌─────────────────┐ ┌──────────────────────────┐  │
│  │ Bot Webhook     │ │ Role & Access   │ │ Core Domain Services     │  │
│  │ Handler (aiogram v3)│ │ Policy Layer    │ │ • Catalog & Visibility   │  │
│  │                 │ │ (RBAC + DTOs)   │ │ • Orders & Receipt Audit │  │
│  └────────┬────────┘ └────────┬────────┘ │ • Enrollment Guard       │  │
│           │                   │          │ • Analytics & Exports    │  │
│           └───────────────────┴──────────┤   (Excel .xlsx / PDF)    │  │
│                                          │ • Notification Outbox    │  │
│                                          └──────────┬───────────────┘  │
└─────────────────────────────────────────────────────┼──────────────────┘
                                                      │ Pooled SQL (PgBouncer)
                                                      ▼
                                        ┌──────────────────────────────┐
                                        │ Neon (Serverless PostgreSQL) │
                                        │ • Users, Roles, Settings     │
                                        │ • Styles → Courses → Lessons │
                                        │ • Orders + Receipt History   │
                                        │ • Enrollments + Progress     │
                                        │ • Bot Chat State / Outbox    │
                                        └──────────────────────────────┘
```

### Why Chat-Only + Private Vault Fits v1 Best
- **Strongest native content protection:** `protect_content: true` blocks forwarding, saving, copying, and OS screenshots on official iOS/Android Telegram apps *(caveat: desktop clients / external cameras cannot be 100% blocked)*.
- **Zero video hosting bills & no 4.5 MB limit:** Admin uploads videos directly to the private channel; bot references `file_id` with zero Vercel bandwidth.
- **Fastest launch:** One webhook, inline button flows, natural receipt photo upload right in chat, and Excel/PDF reports delivered as chat documents.
- **Clean upgrade path to v2:** A Telegram Mini App and S3/R2 storage can be added later as new Delivery / `MediaStoragePort` adapters without rewriting `domain/` or `application/`.

---

## 2. Confirmed & Recommended Tech Stack

| Layer | Choice | Status | Rationale |
| :--- | :--- | :--- | :--- |
| **Delivery Surface (v1)** | **Chat-Only Telegram Bot (`InlineKeyboard`, `protect_content: true`)** | **Confirmed** | Blocks saving/forwarding & mobile screenshots; no Mini App in v1 |
| **Hosting / Compute** | **Vercel (Fluid Compute)** | **Confirmed** | Zero-ops scaling, webhook mode, 300s/800s duration; requires **Vercel Pro** for commercial sales |
| **Database** | **Neon (Serverless PostgreSQL)** | **Confirmed** | Native Vercel integration, built-in PgBouncer pooled URL, zero-pause free tier, DB branching for contract tests |
| **Video Storage (v1)** | **Private Telegram Vault Channel (`file_id` + `message_id`)** | **Confirmed** | $0/mo storage & bandwidth, videos up to 2 GB (4 GB Premium), swappable behind `MediaStoragePort` |
| **ORM** | **SQLAlchemy 2 + psycopg v3** | Recommended | Minimal cold-start footprint on Vercel, explicit column selection (prevents Instructor PII/revenue leakage) |
| **Telegram Bot SDK** | **Python 3.13 (uv) + `aiogram` v3** | Recommended | First-class Python 3.13 (uv) types, Bot API 10.5 alignment, clean webhook & conversation state adapters |
| **Reports Export** | **`exceljs` (.xlsx) + lightweight PDF (`pdfkit` + Vazirmatn)** | Recommended | Avoids heavy Chromium bundles on Vercel serverless; proper RTL Persian shaping sent as chat documents |
| **Async Notification Trigger** | **In-DB outbox + Vercel Cron (or Upstash QStash)** | Open | Reliable retryable Telegram delivery without always-on background loops |

---

## 3. Core Database Schema (PostgreSQL)

All financial numbers should use integer minor units (`BIGINT`, **Rial / `IRR`**) — **never floating point**.

```sql
-- 1. Users & Roles
CREATE TABLE users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  telegram_id     BIGINT UNIQUE NOT NULL,
  username        TEXT,
  first_name      TEXT NOT NULL,
  last_name       TEXT,
  role            TEXT NOT NULL DEFAULT 'STUDENT'
                  CHECK (role IN ('STUDENT', 'INSTRUCTOR', 'ADMIN')),
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Dance Styles
CREATE TABLE dance_styles (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title_en        TEXT NOT NULL,
  title_fa        TEXT NOT NULL,
  description_fa  TEXT,
  cover_key       TEXT,
  sort_order      INT NOT NULL DEFAULT 0,
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Instructors (linked to a users row with role INSTRUCTOR)
CREATE TABLE instructors (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID UNIQUE REFERENCES users(id) ON DELETE SET NULL,
  name_en         TEXT NOT NULL,
  name_fa         TEXT NOT NULL,
  bio_fa          TEXT,
  avatar_key      TEXT,
  sort_order      INT NOT NULL DEFAULT 0,   -- admin-configurable display order
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Many-to-many: an instructor can teach multiple dance styles
CREATE TABLE instructor_styles (
  instructor_id   UUID NOT NULL REFERENCES instructors(id) ON DELETE CASCADE,
  style_id        UUID NOT NULL REFERENCES dance_styles(id) ON DELETE CASCADE,
  PRIMARY KEY (instructor_id, style_id)
);

-- 4. Courses -> Chapters -> Lessons
CREATE TABLE courses (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  style_id        UUID NOT NULL REFERENCES dance_styles(id),
  instructor_id   UUID NOT NULL REFERENCES instructors(id),
  title_en        TEXT NOT NULL,
  title_fa        TEXT NOT NULL,
  description_fa  TEXT,
  cover_key       TEXT,
  level           TEXT NOT NULL DEFAULT 'BEGINNER'
                  CHECK (level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')),
  price_amount    BIGINT NOT NULL CHECK (price_amount >= 0),
  currency        TEXT NOT NULL DEFAULT 'IRR',  -- Rial
  status          TEXT NOT NULL DEFAULT 'DRAFT'
                  CHECK (status IN ('DRAFT', 'PUBLISHED', 'HIDDEN')),
  sort_order      INT NOT NULL DEFAULT 0,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE chapters (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  course_id       UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  title_en        TEXT,
  title_fa        TEXT NOT NULL,
  sort_order      INT NOT NULL DEFAULT 0,
  is_hidden       BOOLEAN NOT NULL DEFAULT FALSE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE lessons (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  chapter_id      UUID NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
  title_en        TEXT,
  title_fa        TEXT NOT NULL,
  description_fa  TEXT,
  visibility      TEXT NOT NULL DEFAULT 'PAID_ONLY'
                  CHECK (visibility IN ('FREE_PREVIEW', 'PAID_ONLY', 'HIDDEN')),
  sort_order      INT NOT NULL DEFAULT 0,
  published_at    TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Lesson Assets (1 lesson -> N items: Video, Audio, Image, PDF, Text, Exercise)
CREATE TABLE lesson_assets (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lesson_id       UUID NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  asset_type      TEXT NOT NULL
                  CHECK (asset_type IN ('VIDEO', 'AUDIO', 'IMAGE', 'PDF', 'TEXT', 'EXERCISE')),
  title_fa        TEXT,
  text_content    TEXT,          -- used for TEXT / EXERCISE
  storage_key     TEXT,          -- private object storage key
  mime_type       TEXT,
  size_bytes      BIGINT,
  duration_sec    INT,
  sort_order      INT NOT NULL DEFAULT 0,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Orders (no duplicate active order per student+course!)
CREATE TABLE orders (
  id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_number            TEXT UNIQUE NOT NULL,  -- e.g., DA-2026-000142
  student_id              UUID NOT NULL REFERENCES users(id),
  course_id               UUID NOT NULL REFERENCES courses(id),
  amount_snapshot         BIGINT NOT NULL,       -- frozen at order creation
  currency                TEXT NOT NULL DEFAULT 'IRR',
  card_number_snapshot    TEXT NOT NULL,         -- snapshot of card shown to buyer
  card_holder_snapshot    TEXT NOT NULL,
  status                  TEXT NOT NULL DEFAULT 'PENDING_PAYMENT'
                          CHECK (status IN (
                            'PENDING_PAYMENT',
                            'PENDING_REVIEW',
                            'APPROVED',
                            'REJECTED',
                            'CANCELLED'
                          )),
  created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Hard DB guard: prevent duplicate PENDING_PAYMENT / PENDING_REVIEW / APPROVED orders
CREATE UNIQUE INDEX uniq_active_order_per_student_course
  ON orders (student_id, course_id)
  WHERE status IN ('PENDING_PAYMENT', 'PENDING_REVIEW', 'APPROVED');

-- 7. Payment Receipts (1 order -> N attempts; preserves full history!)
CREATE TABLE payment_receipts (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id            UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  attempt_no          INT NOT NULL,
  storage_key         TEXT NOT NULL,      -- private S3 key
  telegram_file_id    TEXT,               -- original Bot API file_id
  student_note        TEXT,
  status              TEXT NOT NULL DEFAULT 'PENDING'
                      CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
  rejection_reason    TEXT,
  reviewed_by         UUID REFERENCES users(id),
  reviewed_at         TIMESTAMPTZ,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (order_id, attempt_no)
);

-- 8. Permanent Enrollments (separate from orders for fast access checks & clean revocation)
CREATE TABLE enrollments (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  student_id      UUID NOT NULL REFERENCES users(id),
  course_id       UUID NOT NULL REFERENCES courses(id),
  order_id        UUID UNIQUE NOT NULL REFERENCES orders(id),
  status          TEXT NOT NULL DEFAULT 'ACTIVE'
                  CHECK (status IN ('ACTIVE', 'REVOKED')),
  granted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  revoked_at      TIMESTAMPTZ,
  revoke_reason   TEXT,
  UNIQUE (student_id, course_id)
);

-- 9. Learning Progress (powers "Resume Last Lesson" in My Courses)
CREATE TABLE lesson_progress (
  student_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lesson_id       UUID NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  course_id       UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  last_position   INT NOT NULL DEFAULT 0,   -- seconds for video/audio
  completed       BOOLEAN NOT NULL DEFAULT FALSE,
  last_viewed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (student_id, lesson_id)
);

-- 10. Dynamic Platform Settings (card info, payment guide, etc.)
CREATE TABLE system_settings (
  key             TEXT PRIMARY KEY,
  value_json      JSONB NOT NULL,
  updated_by      UUID REFERENCES users(id),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Notification Outbox (reliable async Telegram messages)
CREATE TABLE notification_events (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  event_type      TEXT NOT NULL,
  recipient_id    UUID NOT NULL REFERENCES users(id),
  payload_json    JSONB NOT NULL,
  status          TEXT NOT NULL DEFAULT 'PENDING'
                  CHECK (status IN ('PENDING', 'SENT', 'FAILED')),
  attempts        INT NOT NULL DEFAULT 0,
  last_error      TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  sent_at         TIMESTAMPTZ
);
```

---

## 4. Order & Receipt State Machine

```text
                       [Student creates order]
                                  │
                                  ▼
                         ┌─────────────────┐
              ┌──────────│ PENDING_PAYMENT │──────────┐
              │          └────────┬────────┘          │
   [Cancel]   │                   │ [Receipt photo    │
              │                   │  sent to bot]     │
              ▼                   ▼                   │
        ┌───────────┐    ┌─────────────────┐          │
        │ CANCELLED │    │ PENDING_REVIEW  │◄────┐    │
        └───────────┘    └────┬───────┬────┘     │    │
              ▲               │       │          │    │
              │    [Approve]  │       │ [Reject  │    │
   [Revoke    │               ▼       │ + reason]│    │
    access]   │        ┌──────────┐   ▼          │    │
              └────────│ APPROVED │ ┌──────────┐ │    │
                       └──────────┘ │ REJECTED ├─┘    │
                         (+ create  └────┬─────┘      │
                          enrollment     │ [New receipt
                          + notify)      │  uploaded]
                                         └────────────┘
                                            [Cancel]
```

**Transactional Guarantee on Approve:**
Inside **one DB transaction**:
1. Lock the `orders` row (`FOR UPDATE`) and verify status is `PENDING_REVIEW`.
2. Mark latest pending `payment_receipts` row as `APPROVED` (`reviewed_by`, `reviewed_at`).
3. Update `orders.status = 'APPROVED'`.
4. `INSERT INTO enrollments (...) ON CONFLICT (student_id, course_id) DO UPDATE SET status = 'ACTIVE', revoked_at = NULL`.
5. Enqueue `PAYMENT_APPROVED` row in `notification_events`.

---

## 5. Receipt Upload Flow (Bot + Mini App Handshake)

```text
Mini App (/checkout/:orderId)
  1. Student sees card number, holder name & amount (from system_settings snapshot)
  2. Student taps "ارسال رسید در ربات" (Send receipt in bot)
  3. Mini App opens deep link: https://t.me/<bot>?start=receipt_<orderNumber>
  4. Bot sets awaiting_receipt_order_id for that user (or matches the latest PENDING_PAYMENT / REJECTED order)
  5. Student sends photo/image document in Telegram chat
  6. Bot downloads image securely via getFile, uploads to private S3 bucket (`receipts/<orderId>/<attempt>.jpg`)
  7. Transaction inserts `payment_receipts` (attempt_no = max + 1), updates `orders.status = 'PENDING_REVIEW'`
  8. Bot replies with confirmation + queues optional alert to Super Admin
```

> **Edge case handled:** If a user sends a photo **without** tapping the deep link first and has exactly one order awaiting a receipt (`PENDING_PAYMENT` or `REJECTED`), prompt them with an inline button confirming *"Attach this receipt to order DA-2026-000142?"* so accidental photos are never attached to the wrong course.

---

## 6. Security & RBAC Architecture

### Authentication
- **Mini App:** Send `window.Telegram.WebApp.initData` to `POST /api/auth/telegram`. Backend validates HMAC-SHA256 using `TELEGRAM_BOT_TOKEN` (per official Telegram spec), rejects stale `auth_date` (e.g., > 24h), upserts user by `telegram_id`, and issues a short-lived signed session token (`Authorization: Bearer`).
- **Bot Webhook:** Verify `X-Telegram-Bot-Api-Secret-Token` header on every incoming webhook `POST` with constant-time comparison.
- **Desktop Web Admin / Instructor (optional):** Support Telegram Login Widget using the same backend HMAC verification and role checks.

### Strict RBAC Enforcement (Server-Side DTO Isolation)
| Endpoint Group | Student | Instructor | Super Admin |
| :--- | :---: | :---: | :---: |
| Catalog (active styles, published courses, free previews) | Read | Read | Full CRUD |
| Paid lesson assets & signed media URLs | **Only if active enrollment AND not HIDDEN** | No | Full |
| Create order / upload receipt / view own orders | Own only | No | Full |
| Instructor analytics (counts & trend chart **only**) | No | **Own courses only (NO amounts, NO PII)** | Full |
| Admin financial reports & buyer details | No | No | **Full** |
| Approve / reject / revoke orders & receipts | No | No | **Full** |
| System settings (bank card info) | Read via order snapshot | No | **Full** |

> **Critical privacy rule for Instructors:** Instructor API SQL queries **never select** `amount_snapshot`, `price_amount`, `card_number_snapshot`, `username`, `first_name`, or `telegram_id`. Reports return strictly aggregated integer counts (`sales_count`, `unique_students_count`, `bucket_date`).

### Media & Content Protection
- Store lesson videos, audio, images, and PDFs in a **private** S3-compatible bucket (public reads disabled).
- Generate **short-lived pre-signed URLs** (e.g., 5–15 min TTL) **only after** checking:
  - `lesson.visibility === 'FREE_PREVIEW'`, **OR**
  - `lesson.visibility === 'PAID_ONLY'` **AND** `course.status === 'PUBLISHED'` **AND** `!chapter.is_hidden` **AND** active `enrollment` exists, **OR**
  - caller is `ADMIN`.
- If Admin marks a lesson or course `HIDDEN`, signed URL issuance stops immediately (even for previous buyers).
- For receipts: **never** make receipt keys public; only the owning student or `ADMIN` can receive a short-lived signed URL.

---

## 7. API Surface Overview

### Auth & Profile
- `POST /api/auth/telegram` — Verify Mini App `initData` → return session + user role
- `GET /api/me` — Current user profile & role

### Student Catalog & Learning
- `GET /api/styles` — Active styles having **at least 1** `PUBLISHED` course (ordered by `sort_order`)
- `GET /api/instructors?styleId=&page=&limit=` — Active instructors with ≥1 published course in style, ordered by `sort_order`, paginated, returning active course count
- `GET /api/instructors/:id/courses?page=&limit=5` — Published courses (max 5 per page, includes `level`, chapter/lesson counts, `isPurchased` flag; no level filter in v1)
- `GET /api/courses/:id` — Course metadata, chapters, lessons (metadata only; free vs locked flags, `price_amount` in `IRR`)
- `GET /api/lessons/:id` — Lesson content + signed asset URLs + `prevLessonId` / `nextLessonId` (visibility + enrollment gated; records open event)
- `PUT /api/lessons/:id/progress` — Save `last_position` & `completed` flag (recomputes `progressPercent`)
- `GET /api/my-courses` — Enrolled active courses with chapter/lesson counts, `progressPercent`, & last viewed lesson
- Note: Database stores UTC `TIMESTAMPTZ`; Telegram bot & PDF/Excel exports render **Jalali (Solar Hijri)** dates (`Intl.DateTimeFormat('fa-IR-u-ca-persian')` / `date-fns-jalali`) and Persian-formatted Rial amounts (`ریال`).

### Orders & Receipts
- `POST /api/orders` — Create order (enforces no duplicate ownership/pending order)
- `GET /api/orders/mine` — Student purchase history (all 5 statuses + rejection reasons)
- `GET /api/orders/:id` — Order summary + receipt history (owner or Admin)
- *(Receipt photo upload handled via Bot webhook → shared `OrderService.attachReceipt()`)*

### Instructor Panel (Strict Count-Only DTOs)
- `GET /api/instructor/analytics?from=&to=&granularity=day|week|month`
- `GET /api/instructor/analytics/export?format=xlsx|pdf&from=&to=&granularity=`

### Super Admin Console
- `CRUD /api/admin/styles`, `/api/admin/instructors`, `/api/admin/courses`, `/api/admin/chapters`, `/api/admin/lessons`, `/api/admin/assets`
- `POST /api/admin/assets/presign-upload` — Direct upload to private S3 bucket
- `GET /api/admin/students` & `PATCH /api/admin/students/:id`
- `GET /api/admin/orders?status=PENDING_REVIEW`
- `POST /api/admin/orders/:id/approve`
- `POST /api/admin/orders/:id/reject` *(requires `reason`)*
- `POST /api/admin/orders/:id/revoke` *(requires `reason`)*
- `GET /api/admin/reports?from=&to=&granularity=&instructorId=&courseId=`
- `GET /api/admin/reports/export?format=xlsx|pdf&...`
- `GET/PUT /api/admin/settings` (card number, card holder, payment instructions)

### Bot Webhook
- `POST /api/bot/webhook` — Telegram Bot API webhook endpoint

---

## 8. Mini App Route Map (Student + Role-Gated Panels)

### Student Routes (Charcoal `#111214` + Matte Gold `#C8A45D`, RTL Persian + English Titles)
1. `/` — Student Home (4 main cards: Browse Courses, My Courses, Instructors, Profile)
2. `/styles` — Dance Style Selection
3. `/instructors` — Instructor Directory
4. `/instructors/:id` — Instructor Courses List
5. `/courses/:id` — Course Details & Free Previews
6. `/orders/:id/pay` — Order Summary & Card-to-Card Instructions
7. `/my-courses` — Purchased Courses & Continue Learning
8. `/my-courses/:courseId` — Chapters & Lessons Accordion
9. `/lessons/:lessonId` — Multi-Asset Lesson Viewer (Video, Audio, Image, PDF, Text, Exercise)
10. `/orders` — Purchase History & Order Statuses
11. `/profile` — Student Profile & Quick Links

### Role-Gated Routes
- `/instructor` — Instructor Analytics Dashboard & Excel/PDF Exports
- `/admin` — Admin Overview & KPIs
- `/admin/orders` — Receipt Review Queue & History Viewer
- `/admin/catalog` — Styles → Instructors → Courses → Chapters → Lessons Builder
- `/admin/users` — Students & Instructors Management
- `/admin/reports` — Full Financial Reports & Exports
- `/admin/settings` — Dynamic Bank Card & Payment Text Settings

---

## 9. Phased Delivery Roadmap (Suggested)

1. **Phase 1 — Core Foundation & Auth:** Database schema, Telegram Bot webhook (`/start`), Mini App `initData` HMAC auth, RBAC middleware, dynamic `system_settings` seed.
2. **Phase 2 — Catalog & Admin Content Builder:** Admin CRUD for styles, instructors, courses, chapters, lessons, private S3 asset uploads, visibility rules (`FREE_PREVIEW`, `PAID_ONLY`, `HIDDEN`).
3. **Phase 3 — Luxury Student Discovery & Player:** All 11 student screens in charcoal/matte-gold RTL UI, signed URL lesson player, progress resume.
4. **Phase 4 — Card-to-Card Orders, Receipt Bot Flow & Notifications:** Order creation guards, bot photo upload handshake, Admin Approve/Reject/Revoke queue, immutable receipt history, outbox notification worker.
5. **Phase 5 — Instructor & Admin Analytics + Exports:** Daily/weekly/monthly/custom trends, strict count-only Instructor isolation, Persian-capable PDF & Excel exports, QA & launch.

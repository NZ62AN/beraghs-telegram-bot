# beraghs (برقص) — Product Requirements & Architecture Document (PRD v1.0)

> **Project:** **beraghs** (برقص) — Multi-Instructor Dance Education Platform on Telegram  
> **Status:** Complete Baseline Specification (v1.0 — Chat-Only Bot) · **Last Updated:** December 30, 2026  
> **Source Inputs:** Persian Product Specification (pages 2–11), Student User Flow v1.0, Student UI Reference PDF (`dance_academy_student_ui_603d4215.pdf`), Confirmed Backend/DB/Storage Decisions (ADR-001 to ADR-004), and Telegram Bot API 10.5 documentation snapshot.  
> **Companion Docs:** [DECISIONS-BACKEND-DB-STORAGE.md](./DECISIONS-BACKEND-DB-STORAGE.md) · [ARCHITECTURE-beraghs-v1.md](./ARCHITECTURE-beraghs-v1.md) · [DESIGN-PATTERNS-AND-ARCHITECTURE.md](./DESIGN-PATTERNS-AND-ARCHITECTURE.md)

---

## Table of Contents
1. [Product Overview & Vision](#1-product-overview--vision)
2. [Confirmed Technical Decisions (ADR Summary)](#2-confirmed-technical-decisions-adr-summary)
3. [User Roles, Permissions & RBAC Matrix](#3-user-roles-permissions--rbac-matrix)
4. [Educational Content Hierarchy & Rules](#4-educational-content-hierarchy--rules)
5. [Purchase, Card-to-Card Payment & State Machine](#5-purchase-card-to-card-payment--state-machine)
6. [Access Control, Ownership & Content Protection](#6-access-control-ownership--content-protection)
7. [Chat-Only Telegram Bot UX & Latest Bot API Features](#7-chat-only-telegram-bot-ux--latest-bot-api-features)
8. [Role Flows & Screen Specifications](#8-role-flows--screen-specifications)
9. [Visual Identity & Localization Standards](#9-visual-identity--localization-standards)
10. [System Architecture & Data Flow](#10-system-architecture--data-flow)
11. [Complete Database Schema (Neon PostgreSQL)](#11-complete-database-schema-neon-postgresql)
12. [Automated Telegram Notifications](#12-automated-telegram-notifications)
13. [Security, Reliability & Operational Constraints](#13-security-reliability--operational-constraints)
14. [Software Engineering Architecture, SOLID & Design Patterns](#14-software-engineering-architecture-solid--design-patterns)
15. [Testing Strategy: TDD with Fake Classes & Contract Tests](#15-testing-strategy-tdd-with-fake-classes--contract-tests)
16. [Explicitly Out of Scope (v1.0) & v2 Upgrade Path](#16-explicitly-out-of-scope-v10--v2-upgrade-path)
17. [Phased Delivery Roadmap & Remaining Decisions](#17-phased-delivery-roadmap--remaining-decisions)

---

## 1. Product Overview & Vision

**beraghs** (برقص) is a centralized, luxury multi-instructor dance education platform delivered natively inside **Telegram**. It unifies dance style discovery, instructor browsing, structured courses, manual card-to-card payment verification, permanent course ownership, protected lesson video delivery, and role-based analytics in one seamless experience.

- **Primary Goal:** Launch a low-friction, low-cost, strongly protected infrastructure for selling and delivering courses from multiple dance instructors without unnecessary operational complexity.
- **Confirmed v1 Delivery Model:** **Chat-only Telegram Bot** powered by inline keyboards (`callback_data`), in-place message editing, deep links, and conversational step prompts — **no Telegram Mini App (HTML/WebApp) in v1**.
- **Core Protection Priority:** Every paid lesson, video, audio file, image, PDF, and exercise is sent with Telegram's **`protect_content: true`** flag to prevent forwarding, saving, copying, and OS-level screenshots on official mobile apps.
- **Core Architectural Guarantee:** Business rules live inside a clean, delivery-agnostic domain/application core so a luxury charcoal/gold **Mini App** or **S3/R2 video backend** can be plugged in during v2 with zero business-logic rewrites.

---

## 2. Confirmed Technical Decisions (ADR Summary)

| Decision ID | Area | Confirmed Choice | Status | Core Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **ADR-001** | **Backend Hosting** | **Vercel (Fluid Compute)** | **Confirmed** | Zero-ops scaling, native webhook execution, fast global deployments |
| **ADR-002** | **Primary Database** | **Neon (Serverless PostgreSQL)** | **Confirmed** | True relational ACID transactions, partial unique indexes, PgBouncer pooling, zero-pause free tier, DB branching |
| **ADR-003** | **Video Storage (v1)** | **Private Telegram Vault Channel (`file_id`)** | **Confirmed** | `$0/mo` storage & egress, supports uploads up to **2 GB** (**4 GB** Premium), native Telegram playback |
| **ADR-004** | **Delivery Surface (v1)** | **Chat-Only Telegram Bot (Inline Keyboards, Bot API 10.x)** | **Confirmed** | Fastest v1 launch + strongest native `protect_content: true` anti-save/anti-screenshot support |
| **Planned v2** | **Optional Upgrades** | Mini App (HTML/WebApp) + Cloudflare R2 / ArvanCloud S3 | Optional | Swappable behind Delivery Adapters & `MediaStoragePort` |

### ADR-001 Detail: Vercel (Fluid Compute)
- **Capacity Expectations** *(with videos bypassing Vercel functions)*:
  - **Registered users:** `50,000 – 500,000+`
  - **Daily active users (DAU):** `5,000 – 20,000+` on Vercel Pro baseline before modest overages
  - **Concurrent requests:** Hundreds to `1,000+` simultaneous webhook hits via shared Fluid Compute concurrency
  - **Max execution duration:** `300s` (Hobby) / `800s` (Pro)
- **Mandatory Constraints:**
  1. **Launch posture & commercial license:** Confirmed for v1 launch starting with zero users so we can run and validate this version quickly; migrate to a dedicated VPS/server (or upgrade to **Vercel Pro** for commercial production) once user traction starts.
  2. **Webhook mode only:** Long polling (`getUpdates`) is incompatible with serverless functions. Verify `X-Telegram-Bot-Api-Secret-Token` on every incoming `POST`.
  3. **4.5 MB request body limit:** Never upload lesson videos or large PDFs through Vercel API routes.
  4. **Pooled SQL connections:** Always connect via Neon's **PgBouncer pooled URL** (`DATABASE_URL`) at runtime.
  5. **Lightweight PDF generation:** Avoid headless Chromium/Playwright bundles; use a lightweight font-embedded renderer (with **Vazirmatn** for Persian RTL shaping).
  6. **No in-process background loops:** Retry notifications via a database outbox table (`notification_events`) triggered by **Vercel Cron** or **Upstash QStash**.
- **Alternative Considered:** Fixed-price VPS (Docker + Coolify) offers predictable bandwidth, no 4.5 MB cap, and persistent workers (`pg-boss`), but adds server maintenance. Remains a straightforward swap later thanks to Clean Architecture.

### ADR-002 Detail: Neon (Serverless PostgreSQL)
- **Why PostgreSQL over NoSQL (Firestore / MongoDB):**
  - Partial unique index (`uniq_active_order_per_student_course`) prevents duplicate active orders at the DB engine level.
  - Multi-table ACID transactions guarantee atomic payment approval + permanent enrollment + notification outbox insertion.
  - Strict column-scoped SQL queries guarantee zero revenue/PII leakage to Instructors.
  - `BIGINT` minor integer currency (`IRR` / Rial) eliminates floating-point rounding bugs.
- **Why Neon:**
  - **Free tier (MVP):** `0.5–1 GB` storage/project, `~100` compute-hours/month, scales to zero after 5 min idle, **never permanently pauses** on inactivity.
  - **Paid path:** Usage-based pay-as-you-go with no forced `$25/mo` minimum.
  - **Synergy:** Native Vercel integration, built-in PgBouncer pooling (`DATABASE_URL`), direct migration URL (`DATABASE_URL_DIRECT`), and **Git-style database branching** for preview environments and TDD contract tests.
- **Alternatives Rejected:** Supabase (free tier pauses after 7 days idle, `$25/mo` Pro floor, unused Auth/BaaS), Prisma Postgres (vendor coupling + op caps), Turso (SQLite rather than PostgreSQL), CockroachDB (retired permanent free tier), Aiven (limited sandbox).

### ADR-003 Detail: Private Telegram Vault Channel (`file_id`)
- **How Videos >50 MB (up to 2 GB / 4 GB) Work:**
  - The `50 MB` Bot API cap only limits *bots uploading new binary files* through `api.telegram.org`.
  - Super Admin uploads master lesson videos directly via the Telegram app (**up to 2 GB** regular, **4 GB** with Telegram Premium) into a **private vault channel** where the bot is an Administrator.
  - The bot delivers videos using `sendVideo` / `copyMessage` referencing Telegram's servers via **`file_id`** — **zero size limit**, **zero Vercel bandwidth**, **`$0/mo` storage**.
- **Required Persistence Fields per Media Asset (mandatory all three):**
  1. `telegram_file_id` *(bound to the current bot token)*
  2. `vault_channel_id` *(private channel identifier)*
  3. `vault_message_id` *(enables re-indexing or re-sending if the bot token ever rotates)*
- **Accepted v1 Trade-Offs:**
  1. **Chat playback only:** Files `>20 MB` cannot be streamed as external HTTP URLs via public Bot API — aligns naturally with ADR-004 (chat-only bot).
  2. **48-hour `deleteMessage` limit:** Bots can delete already-sent messages only within **48 hours**. After 48 hours, previously delivered messages remain in chat (though still protected by `protect_content: true`), while *new* delivery requests are blocked immediately.
  3. **Bot-token binding:** `file_id` strings work only for the bot that received them.
  4. **Offline master backups mandatory:** Always archive original video files outside Telegram.
- **v2 Swap Path:** Implement `S3SignedUrlMediaAdapter` (**Cloudflare R2** for zero egress, or **ArvanCloud S3** for lower latency inside Iran) behind `MediaStoragePort`.

### ADR-004 Detail: Chat-Only Telegram Bot (No Mini App in v1)
- **Why:** Ships faster, requires zero WebApp session/hosting UI overhead, lets students send bank transfer receipt photos directly in the same conversation, and maximizes **`protect_content: true`** deterrence across all paid content.
- **Honest Security Note:** `protect_content: true` disables forwarding, saving to gallery, and copying on official Telegram clients and blocks OS screenshots/screen recording on **official iOS & Android Telegram apps**. No software can guarantee 100% blocking on all desktop/web environments or against an external camera.

---

## 3. User Roles, Permissions & RBAC Matrix

There are strictly **three roles** in v1:

| Role | Persian Title | Core Capabilities | Explicit Restrictions |
| :--- | :--- | :--- | :--- |
| **Student** | هنرجو | Auto-auth via Telegram ID, browse styles/instructors/courses, watch free previews, create card-to-card orders, send receipt photos, view order history, permanently access owned courses & resume progress, receive automated notices | Cannot access unpaid `PAID_ONLY` or `HIDDEN` lessons, cannot repurchase owned courses, cannot transfer ownership |
| **Instructor** | مربی | `/instructor` count-only analytics: total sales count, unique buying students count, sales count per course, trend data (Daily / Weekly / Monthly / Custom range), Excel (`.xlsx`) & PDF chat exports | **Zero access** to prices, payment amounts, revenue, bank card info, buyer personal info (PII), order details, or creating/editing courses/lessons |
| **Super Admin** | مدیر اصلی | `/admin` full control: manage students & instructors, CRUD styles/courses/chapters/lessons/assets/visibility/pricing, review `PENDING_REVIEW` receipts (view full history), Approve / Reject (with reason) / Revoke, edit dynamic bank card settings, full financial reports (Excel/PDF), manage notifications | None |

### Server-Side Permission Matrix
| Capability / Operation | Student | Instructor | Super Admin |
| :--- | :---: | :---: | :---: |
| Browse active styles, published courses, free previews | Read | Read | Full CRUD |
| Receive `PAID_ONLY` lesson media & text | **Active enrollment + not HIDDEN** | No | Full |
| Receive `HIDDEN` lesson / course media | **No (even if purchased)** | No | Full |
| Create order / upload receipt / view own orders | Own only | No | Full |
| Instructor count-only analytics & exports | No | **Own courses only (counts only)** | Full |
| Financial reports (revenue, prices, buyer PII) | No | **Strictly forbidden** | Full |
| Approve / reject / revoke orders & enrollments | No | No | Full |
| Dynamic bank card settings (`system_settings`) | Read via order snapshot | No | Full |

> **Structural Isolation Rule:** Queries powering Instructor analytics **never select** `amount_snapshot`, `price_amount`, `card_number_snapshot`, `username`, `first_name`, `last_name`, or `telegram_id`. Only aggregated integer counts (`sales_count`, `unique_buyers_count`, `bucket_date`) may cross `InstructorStatsReadPort`.

---

## 4. Educational Content Hierarchy & Rules

```text
Dance Style (سبک رقص)
  └── Instructor (مربی)
        └── Course (دوره آموزشی)
              └── Chapter (فصل)
                    └── Lesson (درس)
                          └── Lesson Assets (1..N items)
```

### Supported Lesson Asset Types
1. **Video** (`ویدئو آموزشی`) — delivered via Vault Channel `file_id` + `protect_content: true`
2. **Audio** (`فایل صوتی`) — music loops, counts, breakdowns
3. **Image** (`تصویر`) — posture frames, footwork diagrams
4. **PDF Document** (`فایل PDF`) — printable notes / counts
5. **Rich Text** (`متن آموزشی`) — formatted HTML + expandable quotes + `<tg-spoiler>` tips
6. **Exercise** (`تمرین`) — guided daily practice prompt

### Content Visibility States
| State | Persian Label | Who Can View |
| :--- | :--- | :--- |
| `FREE_PREVIEW` | رایگان / پیش‌نمایش | Everyone (including non-buyers before purchase) |
| `PAID_ONLY` | اختصاصی | Students with an active (`ACTIVE`) enrollment on that published course |
| `HIDDEN` | خارج از نمایش | Nobody — overrides even existing buyers immediately for new requests |

### Confirmed Catalog & Discovery Rules
- **Dynamic data only:** Styles, instructors, courses, chapters, lessons, and bank card settings are always loaded from Neon PostgreSQL — never hardcoded.
- **Active-course visibility rule:** A dance style appears only if it has **≥1 active `PUBLISHED` course**. An instructor appears under a style only if they are active and have **≥1 `PUBLISHED` course** in that style.
- **Course levels:** Every course displays a level label (`Beginner`, `Intermediate`, `Advanced`). **No standalone level filter in v1.**
- **Admin ordering & pagination:** Instructors respect Admin-configured `sort_order` with pagination. Instructor course lists paginate at **max 5 courses per page**.
- **Free future lessons:** Any new lesson added later to an already-purchased course is automatically unlocked at **no extra fee** for existing buyers.
- **Preview integrity:** Free preview lessons never incur extra charges for buyers.

---

## 5. Purchase, Card-to-Card Payment & State Machine

Online payment gateways are out of scope in v1. All purchases use **card-to-card bank transfer** verified manually by the Super Admin inside Telegram chat.

### Order & Receipt State Machine
```text
                        [Student creates order]
                                   │
                                   ▼
                          ┌─────────────────┐
               ┌──────────│ PENDING_PAYMENT │──────────┐
               │          └────────┬────────┘          │
    [Cancel]   │                   │ [Receipt photo    │
               │                   │  sent in chat]    │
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
                          (+ active  └────┬─────┘      │
                           enroll +       │ [New receipt
                           effect)        │  uploaded]
                                          └────────────┘
                                             [Cancel]
```

### Order Status Reference
| Status | Persian Label | Appears in My Courses? | Appears in Purchase History? | Allowed Next Actions |
| :--- | :--- | :---: | :---: | :--- |
| `PENDING_PAYMENT` | در انتظار پرداخت | No | Yes | Upload receipt, Cancel |
| `PENDING_REVIEW` | در انتظار بررسی | No | Yes | Admin Approve, Admin Reject (reason required) |
| `APPROVED` | تأییدشده | **Yes (permanent)** | Yes | Admin Revoke (reason required) |
| `REJECTED` | ردشده | No | Yes (with reason) | Resubmit new receipt (same order), Cancel |
| `CANCELLED` | لغوشده | No | Yes | None (new order allowed later) |

### Step-by-Step Checkout & Receipt Flow
1. Student taps **`خرید دوره`** on a course detail message.
2. **Pre-order guards** check:
   - Student does **not** already hold an `ACTIVE` enrollment for this course.
   - Student does **not** already have an active order (`PENDING_PAYMENT` or `PENDING_REVIEW`) for this course (if one exists, resume it cleanly instead of duplicating).
3. Order is inserted in `PENDING_PAYMENT`, **snapshotting** the current `price_amount` (`IRR`), `card_number`, and `card_holder` from `system_settings`.
4. Bot edits the menu message with course summary, exact Rial amount, card number, account holder, expandable instructions, and **one-tap `copy_text` buttons** for both the card number and payable amount.
5. Student transfers funds and sends the **receipt photo** directly in the same bot chat (`bot_sessions.awaiting_receipt_order_id` tracks context; if a photo arrives without context and the user has 1 waiting order, the bot asks for inline confirmation before attaching).
6. Bot immediately reacts with **`✅` (`setMessageReaction`)**, appends a new `payment_receipts` row (`attempt_no = max + 1`), transitions order to `PENDING_REVIEW`, sends confirmation, and optionally pings Super Admin.
7. Super Admin opens `/admin` review queue and taps **`تأیید و فعال‌سازی`** (`style: "success"`) or **`رد رسید`** (`style: "danger"`, prompts for mandatory text reason).

### Atomic Transaction Guarantee on Approval
Inside **one single Neon PostgreSQL transaction**:
1. Lock the `orders` row (`SELECT ... FOR UPDATE`) and confirm `status = 'PENDING_REVIEW'`.
2. Mark the latest pending `payment_receipts` row as `APPROVED` with `reviewed_by` and `reviewed_at`.
3. Update `orders.status = 'APPROVED'`.
4. `INSERT INTO enrollments (...) ON CONFLICT (student_id, course_id) DO UPDATE SET status = 'ACTIVE', revoked_at = NULL`.
5. Insert `PAYMENT_APPROVED` event into `notification_events` (Transactional Outbox).

> **Immutable Audit Rule:** When a receipt is rejected, the receipt image reference, timestamp, reviewer ID, and rejection reason are **never deleted or overwritten**. Resubmitting creates attempt #2, #3, etc., preserving the full history.

---

## 6. Access Control, Ownership & Content Protection

1. **Permanent ownership:** Approved enrollments have **no expiration date**.
2. **Course-scoped:** Owning one course never unlocks other courses by the same instructor or style.
3. **No duplicate purchase:** An account cannot buy a course it already owns.
4. **Non-transferable:** Ownership is permanently bound to the buyer's `telegram_id`.
5. **Free future updates:** New visible lessons added to an owned course unlock automatically.
6. **Hide overrides ownership:** Moving a course, chapter, or lesson to `HIDDEN` immediately blocks all future delivery requests — including for existing buyers.
7. **Admin revocation:** Revoking an enrollment sets `enrollments.status = 'REVOKED'` (with reason) and notifies the student automatically.
8. **Centralized access formula (`LessonAccessPolicy`):**
   - If `lesson.visibility === 'HIDDEN'` or `chapter.is_hidden` or `course.status === 'HIDDEN'` → **DENY** *(unless caller is `ADMIN`)*.
   - Else if `lesson.visibility === 'FREE_PREVIEW'` → **ALLOW**.
   - Else if `lesson.visibility === 'PAID_ONLY'` and `course.status === 'PUBLISHED'` and `enrollment.status === 'ACTIVE'` → **ALLOW**.
   - Else → **DENY**.
9. **Media protection (`protect_content: true`):** Applied to **every** paid message, video, audio, image, PDF, and exercise sent by the bot — blocking forwarding, saving, copying, and official iOS/Android screenshots *(desktop/web clients and external cameras cannot be 100% blocked)*.

---

## 7. Chat-Only Telegram Bot UX & Latest Bot API Features

Rather than sending dozens of noisy messages, **beraghs v1** uses **modern Bot API 10.x features** to feel as fluid and polished as a native app directly inside Telegram chat:

| Bot API Feature | API Method / Field | Where & How beraghs Uses It |
| :--- | :--- | :--- |
| **Single-screen morphing** | `editMessageMedia` / `editMessageText` / `editMessageCaption` | Edits one pinned menu message in place across Home → Styles → Instructors → Courses → Details → Checkout → History → Profile, keeping chat history clean. |
| **Colored inline buttons** | `InlineKeyboardButton.style` (`primary`, `success`, `danger`) | Highlights primary flows (`خرید دوره`, `درس بعدی`) in blue, positive commits (`ارسال رسید`, `تأیید و فعال‌سازی`) in green, and destructive actions (`رد رسید`, `لغو سفارش`) in red. |
| **Custom emoji button icons** | `InlineKeyboardButton.icon_custom_emoji_id` | Optional subtle gold/minimal icons prepended to key buttons *(requires Telegram Premium on bot owner or Fragment username)*. |
| **One-tap clipboard copy** | `InlineKeyboardButton.copy_text` (`CopyTextButton`) | Copies the **bank card number** and **exact Rial amount** during checkout with Telegram's built-in "Copied to clipboard" toast. |
| **Collapsible text blocks** | `<blockquote expandable>` | Folds long course syllabus chapters and transfer instructions neatly inside message bubbles until tapped. |
| **Presence animations** | `sendChatAction` (`typing`, `upload_video`, `upload_document`) | Signals responsiveness before loading vault videos, menu edits, or Excel/PDF report documents. |
| **Instant receipt reaction** | `setMessageReaction` (`✅`) | Confirms receipt photo intake instantaneously right on the student's uploaded message. |
| **Full-screen celebrations** | `message_effect_id` (private chats) | Triggers celebratory animation bursts when a payment is approved or a student completes 100% of a course. |
| **Private-chat forum topics** | `setMySettings` → `has_topic_sidebar` *(Bot API 10.5)* | Optionally keeps browsing (`فروشگاه دوره‌ها`), active learning (`دوره‌های من`), and orders (`سفارش‌ها`) neatly separated inside one bot. |
| **Structured tables** | `RichMessage` / `RichMessageButton` *(Bot API 10.3)* | Displays clean compact tables for Purchase History and Instructor count-only breakdowns. |
| **Interactive practice hints** | `<tg-spoiler>` | Tap-to-reveal self-check cues inside dance lessons. |
| **Instant callback feedback** | `answerCallbackQuery` (`text` / `show_alert`) | Clears button loading spinners immediately and shows lightweight toasts or lock alerts. |
| **Deep linking** | `https://t.me/<bot>?start=<payload>` | Direct links to specific courses (`course_<id>`), orders (`order_<num>`), or receipt resubmission. |
| **Bot API 10.5 `getMe` typing** | `BotFullInfo` (split from `User`) | Ensures strict Python 3.13 (uv)/SDK compatibility with November 2026 Bot API 10.5. |

---

## 8. Role Flows & Screen Specifications

### A. Student Flows (`/start` — All 11 Screens as Editable Chat Views)
Zero-form authentication: first `/start` creates a single `users` record (`role = 'STUDENT'`) keyed by unique `telegram_id`. Repeat visits match the existing account cleanly.

1. **Student Home (`خانه`):** Hero cover (`Learn · Dance · Shine`), concise welcome copy, expandable quick-guide quote, and 4 primary actions: **Dance Styles**, **Instructors**, **My Courses**, **Profile / Purchase History**.
2. **Dance Style Selection (`سبک‌های رقص`):** Dynamic 2-column button grid (e.g., `Bachata`, `Salsa`, `Tango`, `Cha Cha`) showing only styles with **≥1 published course**.
3. **Instructor Directory (`مربیان`):** Sorted by Admin `sort_order`, paginated, hiding instructors with 0 published courses in the selected style; displays bio and active course count.
4. **Instructor Courses List (`دوره‌های مربی`):** Max **5 courses per page**; each shows English title, short Persian summary, level (`Beginner` / `Intermediate` / `Advanced`), chapter/lesson count, price in **Rial**, and `✓` if owned.
5. **Course Details & Free Preview (`جزئیات دوره`):** Hero cover, instructor, level, chapter/lesson counts, collapsible `<blockquote expandable>` syllabus, price in Rial, **`تماشای پیش‌نمایش رایگان`** (`primary`), and **`خرید دوره`** CTA.
6. **Order Summary & Card-to-Card Checkout (`پرداخت کارت‌به‌کارت`):** Order number, frozen payable amount, dynamic card number & holder name, **`copy_text`** buttons for card & amount, collapsible instructions, and **`ارسال تصویر رسید پرداخت`** (`success`).
7. **My Courses (`دوره‌های من`):** Owned active courses with text/visual **progress % bar** (completed ÷ total visible lessons), chapter/lesson counts, and **`ادامه یادگیری`** button jumping straight to the last viewed lesson.
8. **Chapters & Lessons List (`فصل‌ها و درس‌ها`):** Ordered chapters/lessons showing completed (`✓`), free preview, locked, or accessible states (`HIDDEN` lessons omitted).
9. **Protected Lesson Viewer (`درس آموزشی`):** Sends video from Private Vault Channel via `file_id` + **`protect_content: true`**, accompanied by audio/image/PDF/text/exercise blocks, `<tg-spoiler>` practice cue, **`درس قبلی`**, **`درس بعدی`**, **`ثبت به‌عنوان تکمیل‌شده`**, and **`بازگشت به فصل‌ها`**.
10. **Purchase History (`سوابق خرید`):** Compact table listing course title, order number, **Jalali date** (e.g., `۱۴۰۴/۱۰/۰۹`), amount in Rial, and status. Rejected orders display rejection reason + one-tap **`ارسال رسید جدید`**.
11. **Student Profile (`پروفایل من`):** Telegram display name, username, Telegram ID, active courses count, order count, and quick Home / My Courses / History buttons.

### B. Instructor Flow (`/instructor` — Strict Count-Only Panel)
- Total sales count (integer units only)
- Unique buying students count (integer only)
- Sales count breakdown per course (`RichMessage` table)
- Trend granularity selector: **Daily / Weekly / Monthly / Custom Date Range**
- On-demand **Excel (`.xlsx`)** and **PDF** report exports sent directly via `sendDocument`

### C. Super Admin Flow (`/admin` — Full Operations in Chat)
- **Receipt Review Queue:** Displays receipt photo + order caption + inline **`تأیید و فعال‌سازی`** (`success`) and **`رد رسید`** (`danger`, asks for required reason) + access to previous receipt attempts
- **Catalog & Visibility Management:** Add/edit styles, instructors (`sort_order`), courses, chapters, lessons, pricing (`IRR`), vault video registration (`file_id`, `vault_channel_id`, `vault_message_id`), and `FREE_PREVIEW` / `PAID_ONLY` / `HIDDEN` toggles
- **Users Management:** Activate/deactivate students, assign/link `INSTRUCTOR` role by `telegram_id`
- **Financial Reports:** Total sales count, total revenue, breakdown by instructor & course, approved vs. rejected counts, flexible date ranges, **Excel & PDF exports**
- **System Settings:** Edit live bank card number, account holder name, and payment instructions (`system_settings`)

---

## 9. Visual Identity & Localization Standards

- **Mood:** Luxury, calm, minimal, editorial.
- **Brand Palette** *(used across generated cover images, banners, PDF reports, interactive showcase, and optional v2 Mini App)*:
  - Primary canvas: Charcoal `#0C0D10` / `#14161B`
  - Matte gold accent: `#C8A45D` (bright `#E0C383`, soft tint `rgba(200,164,93,0.11)`)
  - Primary ink: Warm off-white `#F4F1EA`, muted `#9F9B92`
- **Typography:** `Cormorant Garamond` (display wordmark & covers), `Plus Jakarta Sans` (English UI/titles), `Vazirmatn` (Persian RTL text & PDF exports), `JetBrains Mono` (order numbers, card digits, tabular numerals).
- **Bilingual Pairing:** English dance style & course names paired with concise **Persian (RTL)** descriptions and buttons.
- **Currency Formatting:** Integer **Rial (`ریال` / `IRR`)** with Persian numerals (e.g., `۲۵,۰۰۰,۰۰۰ ریال`). Never store floats.
- **Date Storage & Display:** Stored strictly as UTC `TIMESTAMPTZ` in Neon; rendered to users and in PDF/Excel exports using the **Jalali (Solar Hijri)** calendar (e.g., `۱۴۰۴/۱۰/۰۹`).
- **Navigation Ergonomics:** Consistent **`بازگشت` (Back)** and **`خانه` (Home)** buttons on every nested menu.

---

## 10. System Architecture & Data Flow

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                            TELEGRAM PLATFORM                            │
│  ┌────────────────────────────────┐    ┌─────────────────────────────┐  │
│  │  Chat-Only Telegram Bot        │    │  Private Vault Channel      │  │
│  │  • Bot API 10.5 inline menus   │    │  • Admin uploads videos     │  │
│  │  • editMessageMedia morphing   │    │    up to 2 GB (4 GB Prem.)  │  │
│  │  • copy_text, styles, effects  │    │  • Persists file_id +       │  │
│  │  • Receipt photo uploads       │    │    (channel_id, msg_id)     │  │
│  │  • protect_content: true       │    │  • $0 storage / bandwidth   │  │
│  │  • /start, /instructor, /admin │    └──────────────┬──────────────┘  │
│  └──────────────┬─────────────────┘                   │                 │
└─────────────────┼─────────────────────────────────────┼─────────────────┘
                  │ HTTPS POST Webhook                  │ sendVideo /
                  │ (X-Telegram-Bot-Api-Secret-Token)   │ copyMessage
                  ▼                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                 VERCEL (Fluid Compute Serverless API)                   │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────────────┐  │
│  │ Webhook Handler  │  │ RBAC & Access    │  │ Clean Application     │  │
│  │ & Bot Adapters   │─►│ Policy Layer     │─►│ Use Cases + Outbox    │  │
│  │ (aiogram v3)         │  │ (Zero-PII DTOs)  │  │ + Excel/PDF Exports   │  │
│  └──────────────────┘  └──────────────────┘  └───────────┬───────────┘  │
└──────────────────────────────────────────────────────────┼──────────────┘
                                                           │ Pooled SQL
                                                           │ (PgBouncer)
                                                           ▼
                                          ┌──────────────────────────────┐
                                          │ Neon (Serverless PostgreSQL) │
                                          │ • 12 Relational Tables       │
                                          │ • Partial Unique Order Index │
                                          │ • Append-Only Receipt Audit  │
                                          │ • Bot Conversation Sessions  │
                                          │ • Notification Outbox Queue  │
                                          └──────────────────────────────┘
```

### Vercel Serverless Endpoints
| Endpoint | Purpose | Protection |
| :--- | :--- | :--- |
| `POST /api/bot/webhook` | Receives all Telegram Bot API 10.5 updates (commands, callbacks, receipt photos) | Constant-time `X-Telegram-Bot-Api-Secret-Token` validation |
| `GET /api/cron/notifications` | Dispatches pending/retryable rows from `notification_events` outbox | `Authorization: Bearer ${CRON_SECRET}` |
| `GET /api/health` | Lightweight uptime/DB readiness probe (no secrets or PII) | Public minimal response |

---

## 11. Complete Database Schema (Neon PostgreSQL)

All monetary amounts use `BIGINT` minor integer units (**Rial / `IRR`**) — never `FLOAT` or `DECIMAL` approximations. All timestamps are stored as UTC `TIMESTAMPTZ`.

```sql
-- 1. Users & Roles (zero-form login via Telegram ID)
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
  cover_file_id   TEXT,
  sort_order      INT NOT NULL DEFAULT 0,
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Instructors (linked to users row with role INSTRUCTOR)
CREATE TABLE instructors (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID UNIQUE REFERENCES users(id) ON DELETE SET NULL,
  name_en         TEXT NOT NULL,
  name_fa         TEXT NOT NULL,
  bio_fa          TEXT,
  avatar_file_id  TEXT,
  sort_order      INT NOT NULL DEFAULT 0,      -- Admin-configured ordering
  is_active       BOOLEAN NOT NULL DEFAULT TRUE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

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
  cover_file_id   TEXT,
  level           TEXT NOT NULL DEFAULT 'BEGINNER'
                  CHECK (level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')),
  price_amount    BIGINT NOT NULL CHECK (price_amount >= 0),
  currency        TEXT NOT NULL DEFAULT 'IRR', -- Rial integer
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
  spoiler_tip_fa  TEXT,                        -- rendered inside <tg-spoiler>
  visibility      TEXT NOT NULL DEFAULT 'PAID_ONLY'
                  CHECK (visibility IN ('FREE_PREVIEW', 'PAID_ONLY', 'HIDDEN')),
  sort_order      INT NOT NULL DEFAULT 0,
  published_at    TIMESTAMPTZ,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Lesson Assets (Private Vault Channel refs + optional v2 storage_key)
CREATE TABLE lesson_assets (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  lesson_id         UUID NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  asset_type        TEXT NOT NULL
                    CHECK (asset_type IN ('VIDEO', 'AUDIO', 'IMAGE', 'PDF', 'TEXT', 'EXERCISE')),
  title_fa          TEXT,
  text_content      TEXT,                      -- used for TEXT / EXERCISE
  telegram_file_id  TEXT,                      -- bound to current bot token
  vault_channel_id  BIGINT,                    -- private vault channel ID
  vault_message_id  BIGINT,                    -- message ID inside vault channel
  storage_key       TEXT,                      -- optional v2 S3/R2 migration key
  mime_type         TEXT,
  size_bytes        BIGINT,
  duration_sec      INT,
  sort_order        INT NOT NULL DEFAULT 0,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Orders (with partial unique guard preventing duplicate active orders)
CREATE TABLE orders (
  id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_number            TEXT UNIQUE NOT NULL, -- e.g. DA-1404-000142
  student_id              UUID NOT NULL REFERENCES users(id),
  course_id               UUID NOT NULL REFERENCES courses(id),
  amount_snapshot         BIGINT NOT NULL,      -- frozen at order creation
  currency                TEXT NOT NULL DEFAULT 'IRR',
  card_number_snapshot    TEXT NOT NULL,
  card_holder_snapshot    TEXT NOT NULL,
  status                  TEXT NOT NULL DEFAULT 'PENDING_PAYMENT'
                          CHECK (status IN (
                            'PENDING_PAYMENT', 'PENDING_REVIEW',
                            'APPROVED', 'REJECTED', 'CANCELLED'
                          )),
  created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uniq_active_order_per_student_course
  ON orders (student_id, course_id)
  WHERE status IN ('PENDING_PAYMENT', 'PENDING_REVIEW', 'APPROVED');

-- 7. Payment Receipts (immutable append-only history per order)
CREATE TABLE payment_receipts (
  id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  order_id          UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  attempt_no        INT NOT NULL,
  telegram_file_id  TEXT NOT NULL,             -- Bot API photo/doc file_id
  storage_key       TEXT,                      -- optional private S3 backup key
  student_note      TEXT,
  status            TEXT NOT NULL DEFAULT 'PENDING'
                    CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
  rejection_reason  TEXT,
  reviewed_by       UUID REFERENCES users(id),
  reviewed_at       TIMESTAMPTZ,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (order_id, attempt_no)
);

-- 8. Permanent Enrollments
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

-- 9. Learning Progress (powers % bar & Resume Last Lesson)
CREATE TABLE lesson_progress (
  student_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lesson_id       UUID NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  course_id       UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  last_position   INT NOT NULL DEFAULT 0,
  completed       BOOLEAN NOT NULL DEFAULT FALSE,
  last_viewed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (student_id, lesson_id)
);

-- 10. Serverless Bot Conversation State (persists across Vercel invocations)
CREATE TABLE bot_sessions (
  telegram_id               BIGINT PRIMARY KEY,
  last_menu_message_id      BIGINT,            -- edited in place via editMessageMedia
  last_topic_thread_id      BIGINT,            -- optional Bot API 10.5 private topic
  awaiting_receipt_order_id UUID REFERENCES orders(id) ON DELETE SET NULL,
  awaiting_reject_order_id  UUID REFERENCES orders(id) ON DELETE SET NULL,
  step_key                  TEXT,              -- e.g. 'awaiting_receipt' | 'admin_card_edit'
  step_payload_json         JSONB,
  updated_at                TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. Dynamic Platform Settings (card info & payment copy — never hardcoded)
CREATE TABLE system_settings (
  key             TEXT PRIMARY KEY,
  value_json      JSONB NOT NULL,
  updated_by      UUID REFERENCES users(id),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 12. Notification Outbox (reliable retryable Telegram delivery)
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

## 12. Automated Telegram Notifications

| Trigger Event | Recipient | Delivery Details |
| :--- | :--- | :--- |
| Order created | Student | Order number, course, frozen amount, card number & holder, `copy_text` + upload receipt buttons |
| Receipt received | Student | Instant `✅` reaction on photo + confirmation that order entered `PENDING_REVIEW` |
| Payment approved | Student | Approval message with **`message_effect_id` burst** + button opening course in **My Courses** |
| Payment rejected | Student | Recorded rejection reason + button to submit a new receipt against the same order |
| Access revoked / status changed | Student | Updated order/access status notice |
| New lesson published in owned course | Enrolled buyers | Course & lesson title + direct **`مشاهده درس`** button |
| New receipt waiting *(recommended)* | Super Admin | Private alert with order number & direct review button |

> **Confirmed v1 Rule:** No automated Telegram purchase alerts are sent to **Instructors**.

---

## 13. Security, Reliability & Operational Constraints

- **Webhook authentication:** Verify `X-Telegram-Bot-Api-Secret-Token` with constant-time comparison on every incoming webhook `POST`.
- **HTML escaping:** Always escape untrusted user inputs (`&`, `<`, `>`) before interpolating into Telegram `HTML` `parse_mode` messages.
- **No hardcoded secrets or bank cards:** Secrets live strictly in server-side env vars; bank card numbers & holder names live exclusively in Neon `system_settings`.
- **Required Environment Variable Names (never commit values):**
  ```text
  TELEGRAM_BOT_TOKEN=            # From @BotFather (server-only)
  TELEGRAM_WEBHOOK_SECRET=       # Validates X-Telegram-Bot-Api-Secret-Token
  TELEGRAM_VAULT_CHANNEL_ID=     # Private Telegram channel holding master videos
  DATABASE_URL=                  # Neon POOLED (PgBouncer) string for Vercel runtime
  DATABASE_URL_DIRECT=           # Neon DIRECT string for schema migrations only
  CRON_SECRET=                   # Protects /api/cron/notifications retry job
  ```
- **Idempotency:** Webhook updates are processed idempotently (`update_id` / state checks); duplicate taps on `Approve` or `Buy` cannot create duplicate enrollments or orders.
- **Backup & recovery:** Keep offline master backups of every lesson video outside Telegram; enable Neon point-in-time recovery on paid production tiers.
- **Regional latency check:** Verify reachability of Vercel, Neon, and Telegram Bot API from the primary student audience before full public launch.

---

## 14. Software Engineering Architecture, SOLID & Design Patterns

### Clean Architecture Dependency Rule
Dependencies point **strictly inward**:
```text
Delivery (Telegram Bot Webhook, Cron, CLI)
   → Infrastructure (Neon Repos, Vault Media Adapter, Excel/PDF Exporters, Outbox Sender, Fakes)
      → Application (Use Cases, Ports, DTO Mappers, Policies)
         → Domain (Entities, Value Objects, Order State Machine, Errors, Events)
```
`domain/` and `application/` contain **zero** HTTP, SQL/ORM, Telegram SDK, S3 SDK, or global `datetime.now()` dependencies.

### Modular Bounded Contexts
```text
src/
├── shared/
│   ├── kernel/         # Money (IRR), OrderNumber, TelegramId, ClockPort, DomainError
│   └── config/         # Env validation & Composition Root (manual DI)
├── modules/
│   ├── identity/       # Users, zero-form Telegram ID auth, roles
│   ├── catalog/        # Styles, Instructors, Courses, Chapters, Lessons, Visibility
│   ├── orders/         # Orders, Card snapshot, Receipt attempts, State machine
│   ├── enrollments/    # Permanent access, duplicate guards, revocation
│   ├── learning/       # Protected lesson delivery, progress %, prev/next lesson
│   ├── analytics/      # Instructor count-only stats, Admin financials, Excel/PDF
│   ├── notifications/  # Transactional outbox, templates, retry dispatcher
│   └── settings/       # Dynamic bank card & payment instructions
└── app/
    ├── bot/            # Thin aiogram v3 webhook handlers & inline keyboard builders
    └── cron/           # Outbox retry trigger route
```

### SOLID Principles
- **SRP:** One use case per business action (`CreateOrderUseCase`, `AttachReceiptUseCase`, `ApproveOrderUseCase`, `RejectOrderUseCase`, `GetLessonForStudentUseCase`).
- **OCP:** Swap storage (`TelegramVaultMediaAdapter` → `S3SignedUrlMediaAdapter`), delivery (`ChatBot` → `MiniApp`), or exporters (`.xlsx`, `.pdf`) without modifying existing use cases.
- **LSP:** Every in-memory Fake obeys the exact contract of its real PostgreSQL repository (verified by shared contract tests).
- **ISP:** Segregated ports — `InstructorStatsReadPort` exposes *only* integer counts, structurally blocking revenue/PII leakage.
- **DIP:** Constructor-injected ports wired exclusively in the Composition Root.

### Key Design Patterns
- **Repository** (`OrderRepositoryPort`, `CourseRepositoryPort`, `EnrollmentRepositoryPort`, `BotSessionRepositoryPort`)
- **Unit of Work** (`UnitOfWorkPort.run(tx => ...)` for atomic approval + enrollment + outbox)
- **State Machine** (`Order` entity validates legal status transitions and throws typed `InvalidOrderTransitionError`)
- **Value Objects** (`Money` integer `IRR`, `CardSnapshot`, `OrderNumber`, `TelegramId`, `CourseLevel`)
- **Policy / Specification** (`LessonAccessPolicy`, `CanPurchaseCoursePolicy`)
- **Strategy** (`MediaStoragePort`, `ReportExporterPort`)
- **Transactional Outbox** (`notification_events` persists reliably before sending to Telegram)
- **Adapter & Manual DI Composition Root** (thin webhook adapters, zero magic global containers)

---

## 15. Testing Strategy: TDD with Fake Classes & Contract Tests

- **Workflow:** Strict **Red → Green → Refactor** for every business rule and use case.
- **Fake Classes Over Mocks:** Inject deterministic in-memory Fakes (`FakeOrderRepository`, `FakeEnrollmentRepository`, `FakeCourseRepository`, `FakeSettingsRepository`, `FakeNotificationOutbox`, `FakeMediaStorage`, `FakeClock`, `FakeIdGenerator`) instead of mock/spy libraries. Assert observable outcomes (state changes, returned DTOs, outbox events, typed errors).
- **Shared Contract Tests:** Every repository port ships one contract test suite executed against both its **Fake** implementation (fast unit tests) and its **real Neon PostgreSQL** implementation (integration branch tests) so Fakes never drift from SQL constraints.

### Mandatory v1 Test Matrix
1. Zero-form Telegram auth creates exactly one `STUDENT` per `telegram_id` (idempotent repeat visits).
2. Style & instructor directories exclude entries with `0` published courses.
3. Instructor course listing paginates at **max 5 courses/page** and flags owned courses.
4. `CreateOrderUseCase` blocks duplicate ownership and active orders; snapshots price (`IRR`) and dynamic bank card.
5. `AttachReceiptUseCase` increments `attempt_no` and preserves prior rejected receipts and reasons.
6. `ApproveOrderUseCase` atomically marks receipt approved, flips order to `APPROVED`, activates permanent enrollment, and enqueues `PAYMENT_APPROVED`.
7. `RejectOrderUseCase` requires non-empty reason, preserves access lock, and allows resubmission on the same order.
8. `LessonAccessPolicy` allows `FREE_PREVIEW`, denies unpaid `PAID_ONLY`, and denies `HIDDEN` even for existing buyers.
9. `InstructorAnalyticsUseCase` returns strictly integer counts — zero revenue, prices, or buyer PII.
10. `CourseProgress` computes `%` across visible (non-hidden) lessons and supports Previous/Next lesson resolution.
11. `TelegramVaultMediaAdapter` always passes `protect_content: true` on paid asset deliveries.

---

## 16. Explicitly Out of Scope (v1.0) & v2 Upgrade Path

### Out of Scope for v1.0
- **Telegram Mini App (HTML/WebApp)** & embedded web video player
- Online payment gateways / automated bank verification
- Discount / promo codes
- Referral / affiliate programs
- Transferring courses between Telegram accounts
- Device limits or multi-device session management
- Standalone support ticketing desk
- Account recovery / migrating ownership to a new Telegram ID
- Instructor subscriptions
- Instructor course/content creation or editing
- Automatic course access expiration
- Standalone course level filter

### Planned Optional v2 Upgrade Path
- Add **Telegram Mini App** as a new Delivery Adapter without changing `domain/` or `application/`.
- Add **Cloudflare R2** or **ArvanCloud S3** behind `MediaStoragePort` if embedded HTML5 video playback or instant post-48h lesson revocation becomes required.

---

## 17. Phased Delivery Roadmap & Remaining Decisions

### Suggested Phased Implementation
1. **Phase 1 — Core Foundation & Bot Shell:** Neon schema + migrations, `bot_sessions`, webhook security, `/start` zero-form auth, RBAC guards, dynamic `system_settings` seed, Clean Architecture skeleton & Fake-based TDD harness.
2. **Phase 2 — Catalog & Vault Channel:** Admin CRUD for styles, instructors (`sort_order`), courses, chapters, lessons, Private Vault Channel media registration (`file_id`, `channel_id`, `message_id`), visibility states.
3. **Phase 3 — Student Chat-Only UX:** All 11 editable chat screens using Bot API 10.x (`editMessageMedia`, colored buttons, `<blockquote expandable>`, `copy_text`, `<tg-spoiler>`, private topics, progress %, `protect_content: true` lesson player).
4. **Phase 4 — Card-to-Card Orders, Receipt Queue & Outbox:** Pre-order guards, receipt photo upload + `✅` reaction, `/admin` Approve/Reject/Revoke queue, immutable history, `message_effect_id` celebrations, cron-driven notification outbox.
5. **Phase 5 — Analytics, Persian Exports & Launch QA:** `/instructor` count-only panel, Admin financial reports, Vazirmatn PDF & `.xlsx` chat exports, contract tests on Neon branch, production cutover on Vercel Pro.

### Remaining Decisions to Confirm Before Coding
1. **Language, ORM & Test Runner:** Confirm recommended **Python 3.13 (uv) + `aiogram` v3 + SQLAlchemy 2 + psycopg v3 + unittest / pytest** (with Fake classes).
2. **Receipt Photo Storage:** Telegram `file_id` only (Admin-only, `<20 MB`) **vs.** adding a small private object bucket backup.
3. **Notification Retry Trigger:** **Vercel Cron** vs. **Upstash QStash**.
4. **Super Admin Alert:** Ping Admin Telegram chat immediately when a new receipt enters `PENDING_REVIEW`?
5. **`AGENT.md` Expansion Plan:** Currently paused awaiting explicit approval before editing `AGENT.md`.

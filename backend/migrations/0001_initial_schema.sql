-- beraghs v1 — Initial PostgreSQL 16 / Neon Schema Migration
-- Currency rule: strictly integer Iranian Rial (IRR) stored as BIGINT. Never floats, never Toman.
-- Timestamps: UTC TIMESTAMPTZ in DB; formatted as Jalali (Solar Hijri) in UI/exports.

CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY,
    telegram_id     BIGINT NOT NULL UNIQUE,
    username        TEXT,
    first_name      TEXT NOT NULL,
    last_name       TEXT,
    role            TEXT NOT NULL DEFAULT 'STUDENT' CHECK (role IN ('STUDENT', 'INSTRUCTOR', 'ADMIN')),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS dance_styles (
    id              UUID PRIMARY KEY,
    title_en        TEXT NOT NULL,
    title_fa        TEXT NOT NULL,
    description_fa  TEXT,
    cover_file_id   TEXT,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS instructors (
    id              UUID PRIMARY KEY REFERENCES users(id) ON DELETE RESTRICT,
    name_en         TEXT NOT NULL,
    name_fa         TEXT NOT NULL,
    bio_fa          TEXT,
    avatar_file_id  TEXT,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS courses (
    id              UUID PRIMARY KEY,
    style_id        UUID NOT NULL REFERENCES dance_styles(id) ON DELETE RESTRICT,
    instructor_id   UUID NOT NULL REFERENCES instructors(id) ON DELETE RESTRICT,
    title_en        TEXT NOT NULL,
    title_fa        TEXT NOT NULL,
    description_fa  TEXT,
    level           TEXT NOT NULL CHECK (level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')),
    price_irr       BIGINT NOT NULL CHECK (price_irr >= 0),
    currency        TEXT NOT NULL DEFAULT 'IRR' CHECK (currency = 'IRR'),
    status          TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'PUBLISHED', 'HIDDEN')),
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chapters (
    id              UUID PRIMARY KEY,
    course_id       UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title_fa        TEXT NOT NULL,
    title_en        TEXT,
    is_hidden       BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS lessons (
    id              UUID PRIMARY KEY,
    chapter_id      UUID NOT NULL REFERENCES chapters(id) ON DELETE CASCADE,
    course_id       UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title_fa        TEXT NOT NULL,
    title_en        TEXT,
    description_fa  TEXT,
    spoiler_tip_fa  TEXT,
    visibility      TEXT NOT NULL DEFAULT 'PAID_ONLY' CHECK (visibility IN ('FREE_PREVIEW', 'PAID_ONLY', 'HIDDEN')),
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS lesson_assets (
    id                  UUID PRIMARY KEY,
    lesson_id           UUID NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    asset_type          TEXT NOT NULL CHECK (asset_type IN ('VIDEO', 'AUDIO', 'IMAGE', 'PDF', 'TEXT', 'EXERCISE')),
    title_fa            TEXT,
    text_content        TEXT,
    telegram_file_id    TEXT,
    vault_channel_id    BIGINT,
    vault_message_id    BIGINT,
    storage_key         TEXT, -- optional v2 R2/S3 migration key
    duration_sec        INTEGER CHECK (duration_sec IS NULL OR duration_sec >= 0),
    sort_order          INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    id                  UUID PRIMARY KEY,
    order_number        TEXT NOT NULL UNIQUE,
    student_id          UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    course_id           UUID NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    amount_irr          BIGINT NOT NULL CHECK (amount_irr >= 0),
    currency            TEXT NOT NULL DEFAULT 'IRR' CHECK (currency = 'IRR'),
    card_number_snap    TEXT NOT NULL,
    card_holder_snap    TEXT NOT NULL,
    payment_note_snap   TEXT NOT NULL DEFAULT '',
    status              TEXT NOT NULL CHECK (status IN ('PENDING_PAYMENT', 'PENDING_REVIEW', 'APPROVED', 'REJECTED', 'CANCELLED')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enforce at most ONE active order per (student_id, course_id) at the DB level
CREATE UNIQUE INDEX IF NOT EXISTS uniq_active_order_per_student_course
    ON orders (student_id, course_id)
    WHERE status IN ('PENDING_PAYMENT', 'PENDING_REVIEW', 'APPROVED');

CREATE TABLE IF NOT EXISTS payment_receipts (
    id                  UUID PRIMARY KEY,
    order_id            UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    attempt_no          INTEGER NOT NULL CHECK (attempt_no >= 1),
    telegram_file_id    TEXT NOT NULL,
    student_note        TEXT,
    status              TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    rejection_reason    TEXT,
    reviewed_by         UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at         TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (order_id, attempt_no)
);

CREATE TABLE IF NOT EXISTS enrollments (
    id              UUID PRIMARY KEY,
    student_id      UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    course_id       UUID NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    order_id        UUID NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    status          TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'REVOKED')),
    granted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at      TIMESTAMPTZ,
    revoke_reason   TEXT,
    UNIQUE (student_id, course_id)
);

CREATE TABLE IF NOT EXISTS lesson_progress (
    student_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lesson_id           UUID NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    course_id           UUID NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    last_position_sec   INTEGER NOT NULL DEFAULT 0 CHECK (last_position_sec >= 0),
    completed           BOOLEAN NOT NULL DEFAULT FALSE,
    last_viewed_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (student_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS app_settings (
    key             TEXT PRIMARY KEY,
    value_json      JSONB NOT NULL,
    updated_by      UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS notification_events (
    id                  UUID PRIMARY KEY,
    event_type          TEXT NOT NULL CHECK (event_type IN (
                            'ORDER_CREATED',
                            'RECEIPT_RECEIVED',
                            'PAYMENT_APPROVED',
                            'PAYMENT_REJECTED',
                            'ACCESS_REVOKED',
                            'NEW_LESSON_PUBLISHED',
                            'ADMIN_NEW_RECEIPT'
                        )),
    recipient_user_id   UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    payload_json        JSONB NOT NULL DEFAULT '{}'::jsonb,
    status              TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'SENT', 'FAILED')),
    attempts            INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sent_at             TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_notification_events_pending
    ON notification_events (created_at)
    WHERE status = 'PENDING';

CREATE TABLE IF NOT EXISTS bot_sessions (
    telegram_id                 BIGINT PRIMARY KEY,
    last_menu_message_id        INTEGER,
    last_topic_thread_id        INTEGER,
    awaiting_receipt_order_id   UUID REFERENCES orders(id) ON DELETE SET NULL,
    awaiting_reject_order_id    UUID REFERENCES orders(id) ON DELETE SET NULL,
    step_key                    TEXT,
    step_payload_json           JSONB,
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

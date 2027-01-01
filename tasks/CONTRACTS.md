# beraghs — Master Interface Contracts & DI Blueprint (Python 3.13 (uv))

> **Language:** **Python 3.13 (uv)** (migrated from JS/TS per owner decision)  
> **Rule:** Every sub-agent MUST code strictly against these locked `Protocol` & `dataclass` interfaces inside `backend/beraghs/`.  
> **DO NOT** modify `backend/beraghs/shared/` or another module's `ports.py` without Lead Architect approval.  
> **Currency:** Arbitrary-precision Python `int` **Iranian Rial (`IRR` / `ریال`)** only — never `float`, never Toman.

---

## 1. Shared Kernel (`backend/beraghs/shared/kernel/`)

- `types.py` — `CurrencyCode = Literal["IRR"]`, `Role`, `CourseLevel`, `CourseStatus`, `LessonVisibility`, `AssetType`, `OrderStatus`, `ReceiptStatus`, `EnrollmentStatus`, frozen `BankCardSnapshot`.
- `money.py` — frozen `Money(amount: int, currency: Literal["IRR"])` rejecting `bool`, `float`, negatives, and non-`IRR`; helpers `create_money`, `add_money`, `is_zero_money`, `format_rial`.
- `value_objects.py` — `OrderNumber` (`DA-YYYY-NNNNNN`), `TelegramId` (positive `int`), `validate_bank_card_snapshot`.
- `errors.py` — `DomainError`, `ValidationError`, `DuplicateActiveOrderError`, `InvalidOrderTransitionError`, `AccessDeniedError`, `NotFoundError`.
- `ports.py` — `ClockPort`, `IdGeneratorPort`, `TransactionContext`, `UnitOfWorkPort`.

---

## 2. Bounded Module Ports (`backend/beraghs/modules/<name>/application/ports.py`)

| Module | Locked Protocol(s) | Key Rule |
| :--- | :--- | :--- |
| `identity` | `UserRepositoryPort` | Idempotent `upsert_from_telegram`; always defaults new user to `STUDENT`; never overwrites role. |
| `settings` | `SettingsRepositoryPort` | Dynamic bank card settings stored in DB; never hardcoded. |
| `catalog` | `CatalogRepositoryPort` | Active styles/instructors filter (`>=1 PUBLISHED`), `sort_order`, 5 courses/page cap enforced in use case. |
| `orders` | `OrderRepositoryPort` | `find_by_id_for_update`, single active order guard, integer `IRR` + card snapshots, append-only receipt history. |
| `enrollments` | `EnrollmentRepositoryPort` | Permanent course-scoped ownership (`ACTIVE` / `REVOKED`), idempotent `grant_or_reactivate`, revocation reason. |
| `learning` | `LessonProgressRepositoryPort`, `MediaStoragePort` | `SendProtectedAssetRequest.protect_content: Literal[True] = True` enforced at runtime too. |
| `analytics` | `InstructorStatsReadPort`, `AdminReportReadPort`, `ReportExporterPort` | `InstructorStatsDTO` is physically incapable of carrying prices, revenue, or buyer PII. |
| `notifications` | `NotificationOutboxPort`, `NotificationSenderPort` | Transactional outbox with retry attempts; never alerts Instructors about purchases. |
| `app/bot` | `BotSessionRepositoryPort` | DB-backed chat-only bot session state for serverless Vercel cold starts. |

The authoritative Python definitions live directly in `backend/beraghs/modules/*/application/ports.py` and `backend/beraghs/app/bot/ports.py`.

---

## 3. Manual Dependency Injection (`backend/beraghs/shared/config/container.py`)

Zero reflection, zero global mutable singletons. Frozen `AppContainer` dataclass with two factories:
1. `create_test_container(...)` — defaults `clock`, `ids`, `uow` to `FakeClock`, `FakeIdGenerator`, `FakeUnitOfWork`; omitted module ports fail fast with the missing port name.
2. `create_production_container(raw_env, ...)` — validates env vars via `parse_app_env` (never echoing secrets) and wires real PostgreSQL (`psycopg` / `SQLAlchemy 2`), Telegram Vault (`aiogram` v3), and exporter adapters.

## 4. Recommended Production & QA Tooling

- **Bot SDK:** `aiogram` v3 (async webhook mode on Vercel Python serverless function)
- **Web/API:** `FastAPI` (`api/webhook.py`, `api/cron/notifications.py`, `api/health.py`)
- **Database:** `SQLAlchemy 2` + `psycopg[binary]` v3 (local `docker-compose.yml` Postgres 16 → Neon)
- **Exports:** `openpyxl` (`.xlsx`) + `reportlab` with `arabic-reshaper` & `python-bidi` (Vazirmatn RTL PDF)
- **Testing & Lint:** Stdlib `unittest` (runs zero-install right now) + `pytest`, `mypy --strict`, `ruff`

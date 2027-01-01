# beraghs — Design Patterns & Clean Architecture Blueprint

> Dedicated engineering guide for **beraghs** (برقص).  
> Every module, backend service, bot handler, and unit test follows **Clean Architecture**, **SOLID Principles**, purposeful **Design Patterns**, and **TDD with Fake Classes (no mocks)**.

---

## 1. Clean Architecture & The Dependency Rule

Source code dependencies point **strictly inward**. Inner layers know nothing about outer layers (no Express/Fastify, no SQL/ORM, no `aiogram v3`/`aiogram`, no S3 SDK, no `datetime.now()` globals inside `domain/` or `application/`).

```text
┌─────────────────────────────────────────────────────────────────────────┐
│  4. Delivery / Frameworks  (Bot Webhook, HTTP API, Mini App UI, CLI)    │
│     • Parses input, validates HTTP/Telegram signatures, calls use cases │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │  3. Infrastructure Adapters  (PostgreSQL Repos, S3, Telegram API) │  │
│  │     • Implements interfaces (Ports) defined by Application/Domain │  │
│  │  ┌─────────────────────────────────────────────────────────────┐  │  │
│  │  │  2. Application Layer  (Use Cases, Ports, DTOs, Policies)   │  │  │
│  │  │     • Orchestrates workflows (CreateOrder, ApproveReceipt)  │  │  │
│  │  │  ┌───────────────────────────────────────────────────────┐  │  │  │
│  │  │  │  1. Domain Layer  (Entities, Value Objects, Rules)    │  │  │  │
│  │  │  │     • Order state machine, Money (IRR), Access rules  │  │  │  │
│  │  │  └───────────────────────────────────────────────────────┘  │  │  │
│  │  └─────────────────────────────────────────────────────────────┘  │  │
│  └───────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### Layer Rules
1. **Domain:** Pure business logic, entities, value objects, domain errors, and domain events. Zero I/O, zero third-party framework imports.
2. **Application:** Use cases (one clear class/handler per action), port interfaces (`OrderRepository`, `MediaStorage`, `Clock`, `IdGenerator`), strict DTO mappers (e.g., count-only `InstructorAnalyticsDTO`), and authorization policies.
3. **Infrastructure:** Concrete database repositories, S3 pre-signer, Telegram Bot API sender, Excel/PDF renderers, and **in-memory Fake implementations** used in TDD tests.
4. **Delivery:** HTTP controllers, Telegram Bot command/photo handlers, and the **Composition Root** that wires concrete adapters into use cases.

---

## 2. Modular Feature Layout (Bounded Modules)

Instead of grouping everything into flat `controllers/` and `services/` buckets, organize code into **cohesive vertical modules**. Each module owns its own `domain`, `application`, `infrastructure`, `delivery`, and `tests`.

```text
src/
├── shared/
│   ├── kernel/          # Money, OrderNumber, TelegramId, Clock, Result/DomainError
│   ├── auth/            # Telegram initData HMAC verifier, RBAC guards
│   └── config/          # Validated env config & Composition Root
├── modules/
│   ├── identity/        # Users, Telegram zero-form login, roles
│   ├── catalog/         # Styles, Instructors, Courses, Chapters, Lessons, Visibility
│   ├── orders/          # Orders, Card snapshot, Receipt attempts, State machine
│   ├── enrollments/     # Permanent access, revocation, duplicate guards
│   ├── learning/        # Signed lesson assets, progress tracking, prev/next lesson
│   ├── analytics/       # Instructor count-only stats, Admin financials, Excel/PDF exports
│   ├── notifications/   # Outbox table, templates, retryable Telegram dispatcher
│   └── settings/        # Dynamic bank card & payment instructions
└── app/
    ├── api/             # HTTP route registration (thin adapters)
    └── bot/             # Telegram Bot webhook & receipt photo handler (thin adapters)
```

---

## 3. SOLID Principles Applied to beraghs

| Principle | Concrete Rule in beraghs | Example |
| :--- | :--- | :--- |
| **S — Single Responsibility** | One use case, one workflow, one reason to change. | `ApproveOrderUseCase` approves and enqueues an event; it does *not* format Telegram strings or draw PDFs. |
| **O — Open/Closed** | Add new formats, storage providers, or notification channels by adding a new adapter — not editing existing `if/else` chains. | Add `TelegramChannelMediaStorage` alongside `S3MediaStorage` by implementing `MediaStoragePort`. |
| **L — Liskov Substitution** | Every **Fake** class and every real **Repository** must obey the exact same behavioral contract (verified by shared contract tests!). | `FakeOrderRepository` enforces the same unique active order rule as PostgreSQL's partial unique index. |
| **I — Interface Segregation** | Small, role-focused ports instead of one giant `DatabaseService`. | `InstructorStatsReadPort` exposes *only* integer aggregate counts — physically preventing revenue/PII leakage into Instructor code. |
| **D — Dependency Inversion** | Use cases depend on abstractions (`OrderRepositoryPort`, `ClockPort`), never concrete DB clients or Telegram SDKs. | `CreateOrderUseCase` accepts `(orders, courses, settings, enrollments, clock, ids)` via constructor injection. |

---

## 4. Design Patterns Catalogue

1. **Repository Pattern** (`OrderRepositoryPort`, `CourseRepositoryPort`, `EnrollmentRepositoryPort`)
   - Decouples domain queries from SQL/ORM specifics.
2. **Unit of Work / Transaction Runner** (`UnitOfWorkPort.run(async (tx) => ...)`)
   - Guarantees `ApproveOrderUseCase` atomically updates `orders`, marks `payment_receipts`, upserts `enrollments`, and enqueues `notification_events` in one transaction.
3. **State Machine Pattern** (`OrderStatusTransition`)
   - Explicitly encodes allowed transitions (`PENDING_PAYMENT → PENDING_REVIEW → APPROVED | REJECTED`, `REJECTED → PENDING_REVIEW`, etc.) inside the domain entity. Illegal transitions throw typed `InvalidOrderTransitionError`.
4. **Value Object Pattern** (`Money`, `CardSnapshot`, `OrderNumber`, `TelegramId`, `CourseLevel`)
   - Eliminates primitive obsession and floating-point money bugs (`Money` enforces non-negative integer `IRR` / Rial).
5. **Policy / Specification Pattern** (`LessonAccessPolicy`, `CanPurchaseCoursePolicy`)
   - Centralizes access decisions:
     - `HIDDEN` → always denied (even for buyers)
     - `FREE_PREVIEW` → always allowed
     - `PAID_ONLY` → allowed only when `course.status === 'PUBLISHED' && !chapter.isHidden && enrollment.isActive`
6. **Strategy Pattern**
   - `MediaStoragePort` (`S3SignedUrlStorage` vs `TelegramVaultStorage`)
   - `ReportExporterPort` (`ExcelReportExporter` vs `PdfReportExporter`)
7. **Transactional Outbox / Domain Events** (`OrderApprovedEvent`, `OrderRejectedEvent`, `LessonPublishedEvent`)
   - Persists notification jobs inside the same DB transaction so Telegram delivery failures never roll back a student's paid enrollment.
8. **Adapter Pattern**
   - Thin adapters translate Telegram Bot API updates, Mini App `initData`, and HTTP payloads into clean application commands/queries.
9. **Composition Root (Manual DI)**
   - Wires production adapters at startup (`server.ts`) and Fake classes inside unit tests — zero magic global singletons or heavy reflection containers required.

---

## 5. Strict TDD Strategy: Fake Classes Over Mocks

### Why Fake Classes (Not Mocks)?
- **Mocks** couple tests to internal method call counts and break during safe refactoring.
- **Fakes** are real, lightweight, working in-memory implementations of our **Ports** (`FakeOrderRepository`, `FakeEnrollmentRepository`, `FakeCourseRepository`, `FakeSettingsRepository`, `FakeNotificationOutbox`, `FakeMediaStorage`, `FakeClock`, `FakeIdGenerator`).
- Tests assert **observable business outcomes** (order status, enrollment created, receipt attempt history preserved, signed URL denied for `HIDDEN` lessons) — never implementation trivia.

### Mandatory Red → Green → Refactor Workflow
1. **Red:** Write a failing unit test describing one business rule using Fake classes (e.g., *"rejecting an order preserves prior receipt and lets student submit attempt #2"*).
2. **Green:** Write the smallest clean domain/use-case code that satisfies the test.
3. **Refactor:** Extract value objects, remove duplication, keep interfaces segregated, and re-run tests.

### Example Port + Fake Blueprint

```ts
// Domain/Application Port (small, segregated)
export interface ClockPort {
  now(): Date;
}

export class FakeClock implements ClockPort {
  constructor(private current: Date) {}
  now(): Date {
    return new Date(this.current.getTime());
  }
  advanceMinutes(minutes: number): void {
    this.current = new Date(this.current.getTime() + minutes * 60_000);
  }
}

export interface OrderRepositoryPort {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
  findActiveForStudentAndCourse(studentId: string, courseId: string): Promise<Order | null>;
}

// In-memory Fake obeying the exact same contract as PostgreSQL
export class FakeOrderRepository implements OrderRepositoryPort {
  private readonly items = new Map<string, Order>();

  async save(order: Order): Promise<void> {
    const active = await this.findActiveForStudentAndCourse(order.studentId, order.courseId);
    if (active && active.id !== order.id && order.isActiveState()) {
      throw new DuplicateActiveOrderError(order.studentId, order.courseId);
    }
    this.items.set(order.id, order.clone());
  }

  async findById(id: string): Promise<Order | null> {
    return this.items.get(id)?.clone() ?? null;
  }

  async findActiveForStudentAndCourse(studentId: string, courseId: string): Promise<Order | null> {
    for (const order of this.items.values()) {
      if (order.studentId === studentId && order.courseId === courseId && order.isActiveState()) {
        return order.clone();
      }
    }
    return null;
  }
}
```

### Contract Testing Rule
For every repository port, write **one shared contract test suite** (`orderRepository.contract.ts`). Run it against:
1. `FakeOrderRepository` on every fast unit test run.
2. The real DB repository during integration tests — guaranteeing Fakes never drift from production behavior.

### Core Test Scenarios Required Before Shipping v1
- Zero-form Telegram auth creates exactly one `STUDENT` per `telegram_id` (idempotent on repeat visits).
- Style & instructor discovery hide styles/instructors with 0 published courses.
- Instructor course list paginates at max 5 courses/page and tags owned courses.
- `CreateOrderUseCase` blocks duplicate ownership and duplicate active orders, snapshots price (`IRR`) and dynamic bank card info.
- `AttachReceiptUseCase` increments `attempt_no` and preserves prior rejected receipts + reasons.
- `ApproveOrderUseCase` atomically approves receipt, activates permanent enrollment, and queues `PAYMENT_APPROVED`.
- `RejectOrderUseCase` requires non-empty reason, keeps access locked, and allows resubmission.
- `LessonAccessPolicy` grants `FREE_PREVIEW`, blocks `PAID_ONLY` without enrollment, and blocks `HIDDEN` even for existing buyers.
- `InstructorAnalyticsUseCase` returns **only integer counts** (never amounts or buyer PII).
- `CourseProgress` computes accurate `%` across visible (non-hidden) lessons and tracks previous/next navigation.

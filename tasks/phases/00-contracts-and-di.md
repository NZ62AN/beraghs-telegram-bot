# Phase 0 — Shared Contracts, Value Objects & Manual DI (`BRG-001` to `BRG-003`)

**Owner:** Lead Architect · **Runs FIRST before any parallel sub-agents start.**

## BRG-001 — Shared Kernel Value Objects & Errors
- **Branch:** `feat/BRG-001-shared-kernel`
- **Folder:** `src/shared/kernel/`
- **Deliverables:**
  - `Money` (strictly non-negative integer `IRR` / Rial, `bigint`)
  - `OrderNumber` (`DA-1404-XXXXXX`)
  - `TelegramId` (`bigint`)
  - Enums/unions: `Role`, `CourseLevel`, `CourseStatus`, `LessonVisibility`, `AssetType`, `OrderStatus`, `ReceiptStatus`, `EnrollmentStatus`
  - Typed domain errors (`DuplicateActiveOrderError`, `InvalidOrderTransitionError`, `AccessDeniedError`, `ValidationError`)

## BRG-002 — Shared Ports, `FakeClock` & `FakeUnitOfWork`
- **Branch:** `feat/BRG-002-shared-ports`
- **Folder:** `src/shared/kernel/` + `src/shared/fakes/`
- **Deliverables:**
  - `ClockPort`, `IdGeneratorPort`, `UnitOfWorkPort`
  - Deterministic `FakeClock`, `FakeIdGenerator`, and `FakeUnitOfWork`

## BRG-003 — Manual DI Composition Root (`AppContainer`)
- **Branch:** `feat/BRG-003-di-container`
- **Folder:** `src/shared/config/`
- **Deliverables:**
  - `env.ts` (validates required env names without exposing secrets or bank cards)
  - `container.ts` exposing `create_test_container(...)` and `create_production_container(env)` matching `tasks/CONTRACTS.md`

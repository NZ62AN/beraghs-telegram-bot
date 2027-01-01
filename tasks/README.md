# beraghs — Multi-Agent Task Orchestration Playbook

> **Board:** Visual Jira board inside `public/beraghs-interactive.html` (**Tasks** tab)  
> **Source of truth:** `tasks/board.json` (sync updates back here when exporting from the HTML board)  
> **Contracts (MUST read first):** [`CONTRACTS.md`](./CONTRACTS.md) · **Sub-agent briefs:** [`AGENT-PROMPTS.md`](./AGENT-PROMPTS.md)  
> **Core Specs:** [`../docs/PRD-beraghs-v1.md`](../docs/PRD-beraghs-v1.md) · [`../docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md`](../docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md) · [`../docs/DECISIONS-BACKEND-DB-STORAGE.md`](../docs/DECISIONS-BACKEND-DB-STORAGE.md)

---

## Folder Structure

```text
tasks/
├── README.md                          # This playbook & review/PR workflow
├── board.json                         # Live task board data (Todo / In Progress / Test / Done)
├── CONTRACTS.md                       # Locked interfaces, Value Objects & DI Container contract
├── AGENT-PROMPTS.md                   # Exact briefs for all 10 parallel agents
└── phases/
    ├── 00-contracts-and-di.md         # BRG-001 to BRG-003 (Lead Architect first)
    ├── 01-tdd-red-tests.md            # BRG-004 to BRG-011 (TDD Red — Fake classes, no mocks)
    ├── 02-module-implementations.md   # BRG-012 to BRG-019 (TDD Green & Refactor)
    ├── 03-bot-delivery-and-cron.md    # BRG-020 to BRG-021 (Chat-only Bot API 10.5 + Cron)
    └── 04-review-e2e-uat.md           # BRG-022 to BRG-024 (Local Docker Postgres, E2E & UAT)
```

---

## Strict 4-Stage Parallel Execution & PR Workflow

### Stage 0 — Contracts & DI First (Single Lead Architect, Zero Conflicts)
1. Implement `BRG-001`, `BRG-002`, and `BRG-003` **before** launching parallel agents.
2. Freeze all shared Value Objects (`Money` in integer `IRR` / Rial, `OrderNumber`, `TelegramId`), Port interfaces, shared Fakes (`FakeClock`, `FakeIdGenerator`), and the manual **DI Composition Root** (`AppContainer`).
3. Merge directly to `main` (or approve PR first). Every parallel agent branches from this exact commit.

### Stage 1 — TDD Red Round (Parallel Test Agents)
- Agents write **only** failing unit tests, contract test suites (`test_contracts.py`), and lightweight in-memory `Fake*Repository` classes.
- **No production logic** written yet. **No mock/spy frameworks** allowed.
- Branch naming: `test/BRG-00X-<module>` (one git worktree per agent).
- Each agent opens a PR against `main`. Lead verifies tests fail for the *right* reason (missing implementation, not syntax errors) and align with `PRD` + `CONTRACTS.md`.

### Stage 2 — Implementation Round (Up to 10 Parallel Module Agents)
- Each agent works **exclusively inside its assigned folder** (e.g., `src/modules/orders/`), making zero edits to sibling modules or shared contracts without Lead approval.
- Implements Domain + Application use cases + Infrastructure adapters (Neon repo + Fake compliance) to turn Stage 1 tests **GREEN**, then refactors cleanly.
- Branch naming: `feat/BRG-0XX-<module>`.
- Opens PR against `main` with test output attached.

### Stage 3 — Mandatory Code Review Loop (Return to SAME Agent)
Lead reviews **every PR** against this non-negotiable checklist:
1. Clean Architecture inward rule (`domain` / `application` have zero HTTP, SQL, ORM, `aiogram v3`, or `datetime.now()` imports).
2. Exact contract compliance (`CONTRACTS.md`) — zero interface drift.
3. Currency is strictly integer **`IRR` (Rial)** (`Money` Value Object, never floats or Toman).
4. **Instructor isolation:** zero prices, amounts, revenue, card numbers, or buyer PII cross `InstructorStatsReadPort`.
5. **Content protection:** paid Telegram sends always pass `protect_content: true`; `HIDDEN` overrides active enrollments.
6. **Dynamic settings:** zero hardcoded bank card numbers, secrets, or tokens.
7. All unit & contract tests pass using **Fake classes** (no mocks).
8. `uv run pytest`, `uv run mypy --strict`, and `uv run ruff` pass cleanly.

> **Rejection Rule:** If ANY checklist item fails, mark the task back to `In Progress` with `reviewStatus: "changes_requested"` and return the exact review notes **to the SAME agent**. Do **not** terminate the agent until the PR passes review and is merged.

### Stage 4 — Local Integration, E2E & UAT (Before Vercel/Neon)
- Run local PostgreSQL via `docker compose up -d postgres` (on a Docker-capable machine) to execute all `test_contracts.py` suites against real Postgres + partial unique indexes + atomic transactions.
- Run full **End-to-End (E2E)** simulated Telegram webhook updates covering `/start` → Style → Instructor → Course → Buy (Rial `copy_text`) → Receipt Photo (`✅` reaction) → `/admin` Approve (`message_effect_id`) → My Courses (`%` bar) → Protected Vault Lesson (`protect_content: true`) → Reject & Resubmit history → `/instructor` count-only check.
- Execute **UAT** sign-off checklist (`BRG-024`). Only after UAT passes move to Neon & Vercel deployment configuration.

---

## Board Status Transitions
- **`todo`** — Ready to start (check `dependsOn` first).
- **`inprogress`** — Assigned agent actively coding on branch/worktree (or fixing review feedback).
- **`test`** — PR opened; running TDD/contract/E2E tests and waiting on Lead code review.
- **`done`** — Review approved, PR merged into `main`.

> **Environment note:** In cloud sandbox sessions without Docker or spawned sub-agents, use the exact same task board, contracts, and Fake-based tests sequentially in one workspace, and run `docker-compose.yml` locally when testing real PostgreSQL.

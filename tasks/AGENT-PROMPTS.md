# beraghs — Parallel Sub-Agent Briefs (10 Agents)

> Before starting, **every** agent MUST read:
> 1. `docs/PRD-beraghs-v1.md`
> 2. `docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md`
> 3. `docs/DECISIONS-BACKEND-DB-STORAGE.md`
> 4. `tasks/CONTRACTS.md` (locked — zero interface drift)
> 5. `tasks/README.md` (PR & review-loop rules)

---

## Ownership Matrix (Zero Merge Conflicts)

| Agent # | Name | Exclusive Write Path | TDD Red Task | Impl Task |
| :--- | :--- | :--- | :--- | :--- |
| **Lead** | Architect & Reviewer | `src/shared/`, `tasks/`, PR reviews, merges | — | `BRG-001`–`BRG-003`, `BRG-022`–`BRG-024` |
| **Agent 1** | Identity Agent | `src/modules/identity/` | `BRG-004` | `BRG-012` |
| **Agent 2** | Catalog Agent | `src/modules/catalog/` | `BRG-005` | `BRG-013` |
| **Agent 3** | Settings Agent | `src/modules/settings/` | `BRG-006` | `BRG-014` |
| **Agent 4** | Orders Agent | `src/modules/orders/` | `BRG-007` | `BRG-015` |
| **Agent 5** | Enrollments Agent | `src/modules/enrollments/` | `BRG-008` | `BRG-016` |
| **Agent 6** | Learning & Vault Agent | `src/modules/learning/` | `BRG-009` | `BRG-017` |
| **Agent 7** | Analytics & Export Agent | `src/modules/analytics/` | `BRG-010` | `BRG-018` |
| **Agent 8** | Notifications Agent | `src/modules/notifications/` | `BRG-011` | `BRG-019` |
| **Agent 9** | Bot Delivery Agent | `src/app/bot/` | — | `BRG-020` |
| **Agent 10** | Cron & E2E Agent | `src/app/cron/`, `tests/e2e/` | — | `BRG-021`, `BRG-023` |

---

## Reusable Sub-Agent Prompt Template

Replace `<AGENT>`, `<TASK_ID>`, `<BRANCH>`, `<MODULE_PATH>`, and `<PHASE>` before launching:

```text
You are <AGENT> working on beraghs (برقص), a chat-only Telegram Bot dance academy.
First read: docs/PRD-beraghs-v1.md, docs/DESIGN-PATTERNS-AND-ARCHITECTURE.md,
docs/DECISIONS-BACKEND-DB-STORAGE.md, tasks/CONTRACTS.md, and your ticket in tasks/phases/.

Your task: <TASK_ID> on branch <BRANCH> (git worktree isolated).
Allowed write directory ONLY: <MODULE_PATH>
Phase: <PHASE: TDD-RED (failing tests + Fakes only) OR TDD-GREEN (implementation to pass tests)>

Hard rules:
- Use exact interfaces from tasks/CONTRACTS.md (do NOT modify src/shared/ or sibling modules).
- Currency is strictly integer IRR (Rial) via Money — never float, never Toman.
- Zero HTTP/ORM/aiogram v3/datetime.now() imports inside domain/ or application/.
- Use Fake classes — NO mock or spy frameworks.
- Instructor code MUST NEVER read or return prices, revenue, card info, or buyer PII.
- Paid Telegram media deliveries MUST type-enforce protect_content: true.
- Open a PR against main with test output. If the Lead requests changes, stay alive and fix every item on the SAME branch until approved and merged.
```

---

## Review Return Loop Protocol
When the Lead finds an issue during code review:
1. Lead moves the ticket back from `test` → `inprogress` in `tasks/board.json`.
2. Lead sets `reviewStatus: "changes_requested"` and records exact file/line feedback in `reviewNotes`.
3. Same agent fixes the issues on the **exact same PR branch**, re-runs tests, and moves the ticket back to `test`.
4. Repeat until **every** review rule passes → Lead approves and merges PR → moves ticket to `done`.

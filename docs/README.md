# Telegram Bot Documentation Reference

Collected reference documentation compiled from official [Telegram Bot documentation](https://core.telegram.org/bots) and related ecosystem docs (snapshot date: **December 30, 2026**; latest Bot API release noted: **Bot API 10.5**, November 22, 2026).

## Project Planning (beraghs)

- [beraghs — PRD v1.0](./PRD-beraghs-v1.md) — Consolidated product requirements, roles, content hierarchy, card-to-card flow, student user journey, architecture standards, and open decisions.
- [beraghs — System Architecture v1.0](./ARCHITECTURE-beraghs-v1.md) — Hybrid Bot + Mini App architecture, PostgreSQL schema, order/receipt state machine, security/RBAC isolation, API map, and phased delivery roadmap.
- [beraghs — Design Patterns & Clean Architecture](./DESIGN-PATTERNS-AND-ARCHITECTURE.md) — Concentric layers, SOLID principles, modular layout, Design Patterns catalogue, and TDD with Fake classes blueprint.
- [beraghs — Backend, Database & Storage Decisions](./DECISIONS-BACKEND-DB-STORAGE.md) — ADR log locking Vercel, Neon PostgreSQL, and Private Telegram Vault Channel (`file_id`), trade-offs, env var names, and open items.
- [`CLAUDE.md`](../CLAUDE.md) & [`AGENT.md`](../AGENT.md) — Engineering and AI agent guardrails at the repository root.

## Telegram Bot Reference Docs

1. [01. Getting Started & BotFather Setup](./01-getting-started-botfather.md) — Creating a bot, securing your HTTP API token, configuring commands menus, and calling `getMe`, `getUpdates`, and `sendMessage`.
2. [02. Updates, Webhooks & Long Polling](./02-updates-webhooks-polling.md) — Choosing between `getUpdates` and `setWebhook`, verifying `X-Telegram-Bot-Api-Secret-Token`, file limits, rate limits, and Local Bot API Server.
3. [03. Bot Features, Keyboards & Formatting](./03-features-keyboards-formatting.md) — Inline keyboards, callback queries, deep linking, `MarkdownV2` / `HTML` formatting, group privacy mode, inline mode, and Telegram Business bots.
4. [04. Mini Apps, Payments & Telegram Stars](./04-mini-apps-and-payments.md) — Building Telegram Mini Apps (`WebApp` SDK), charging digital goods in Telegram Stars (`XTR`), and physical goods payment flows.
5. [05. Bot API Changelog (2025–2026)](./05-bot-api-changelog-2025-2026.md) — Highlights from Bot API 8.x, 9.x, and 10.0–10.5 including `setMySettings`, `BotFullInfo`, `Widget`, `RichMessage`, and guest mode.
6. [06. Frameworks & Architecture Guide](./06-frameworks-and-architecture.md) — Comparison of `grammY`, `Telegraf`, `aiogram`, and `python-telegram-bot` with quick-start patterns.

## Official Primary Sources

- **Bots Overview:** <https://core.telegram.org/bots>
- **Bot API Reference & Changelog:** <https://core.telegram.org/bots/api>
- **Bot Features:** <https://core.telegram.org/bots/features>
- **From BotFather to "Hello World":** <https://core.telegram.org/bots/tutorial>
- **Telegram Mini Apps (WebApps):** <https://core.telegram.org/bots/webapps>
- **Bot Payments (Digital / Stars):** <https://core.telegram.org/bots/payments-digital>
- **Bot Payments (Physical Goods):** <https://core.telegram.org/bots/payments>
- **BotFather on Telegram:** <https://t.me/BotFather>

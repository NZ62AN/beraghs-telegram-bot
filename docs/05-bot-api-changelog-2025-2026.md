# 05. Bot API Changelog Summary (2025–2026)

**Primary source:** <https://core.telegram.org/bots/api#changelog>

Snapshot compiled on **December 30, 2026**. Check the live changelog link above for exact JSON field signatures.

---

## Late 2026 Releases (Bot API 10.x Series)

### Bot API 10.5 — November 22, 2026
- **Programmatic settings (`setMySettings`):** Bots can programmatically update privacy mode, inline mode settings, group addition permissions, forum topic modes in private chats (`has_topic_sidebar`), and callback query reception behavior.
- **`BotFullInfo` split from `User`:** `getMe` now returns `BotFullInfo` instead of `User`. Bot-only metadata (such as `active_usernames`, `inline_query_placeholder`, and `needs_inline_query_location`) moved out of `User` into `BotFullInfo`.
- **Callback query update:** `CallbackQuery` supports targeting buttons inside bot-sent messages via `inline_message_id` instead of `message`.
- **Bot invite links:** Bot owners can invite up to 10 users at once via `https://t.me/botinvite/<bot_username>`.
- **Other additions:** Expanded bot-to-bot communication, business bot management improvements, and nested block structures in rich quotations.

### Bot API 10.4 — November 9, 2026
- **Widgets:** Added `Widget` class and `widget` field on `Message` and `ExternalReplyInfo` for HTML widgets inside messages.

### Bot API 10.3 — August 24, 2026
- **Rich messages:** Added `RichMessageButton` for interactive buttons inside `RichMessage`, plus topic linking and private chat refinements.

### Bot API 10.0 — May 8, 2026
- **Guest mode:** Allowed bots to be summoned via `@botname` and respond inside chats they are not full members of.
- **2026 theme:** Broader 10.x updates expanded AI-assistant workflows, rich messages (tables/lists), ephemeral group messages, and interactive inline controls.

---

## Early–Mid 2026 (Bot API 9.x Series)

- **Streamed replies:** Broadened `sendMessageDraft` support for streaming assistant-style output.
- **Polls:** Updated quiz poll handling (`correct_option_ids` alignments).
- **Managed bot tokens:** Added `getManagedBotToken` and `replaceManagedBotToken`.
- **Custom emoji:** Expanded custom emoji support for verified/premium bots.

---

## 2025 (Bot API 8.x Series)

- Expanded **Telegram Business** bot automation (dedicated business connection IDs and automated chat workflows).
- Advanced **Mini App** capabilities (full-screen mode, device/secure storage, UI ergonomics).
- Refined **Telegram Stars (`XTR`)** digital payments and subscription features.

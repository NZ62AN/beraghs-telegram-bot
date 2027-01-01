# 01. Getting Started & BotFather Setup

**Primary sources:**
- <https://core.telegram.org/bots/tutorial>
- <https://core.telegram.org/bots/features>
- <https://core.telegram.org/bots/api>

---

## 1. Create a Bot with @BotFather

1. Open Telegram and search for the official verified **@BotFather** (`https://t.me/BotFather`).
2. Press **Start** and send `/newbot`.
3. Provide a **Display Name** (e.g., `My Helper Bot`).
4. Provide a unique **Username** ending in `bot` (e.g., `my_helper_bot`).
5. Save the returned **HTTP API Token** (format: `<bot_id>:<secret>`).

> **Security note:** Treat the bot token like a password. Store it in server-side environment variables (`TELEGRAM_BOT_TOKEN`), never commit it to source control, and never expose it in client-side browser code.

---

## 2. Configure the Commands Menu

Run `/setcommands` in `@BotFather` (or `/mybots` -> select bot -> **Edit Bot** -> **Commands**) and send one entry per line without a leading slash:

```text
start - Start the bot and see the welcome message
help - Get information about how to use this bot
settings - Update your preferences
feedback - Send a message to the support team
```

### Formatting Rules
- Do **not** include the leading `/`.
- Lowercase English letters, digits, and underscores only (no spaces), up to 32 characters.
- Descriptions appear in Telegram's autocomplete `/` popup and the dedicated **Menu** button next to the input bar.
- You can also configure commands programmatically using the Bot API method `setMyCommands`.

---

## 3. Base Request URL & Testing with `getMe`

All Bot API calls are HTTPS requests to:

```text
https://api.telegram.org/bot<YOUR_BOT_TOKEN>/<METHOD_NAME>
```

Verify your token using **`getMe`**:

```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getMe"
```

> **Bot API 10.5 note (Nov 22, 2026):** `getMe` now returns a dedicated `BotFullInfo` object (split out from `User`), which includes fields such as `active_usernames`, `inline_query_placeholder`, and `needs_inline_query_location`.

Example response shape:

```json
{
  "ok": true,
  "result": {
    "id": 123456789,
    "is_bot": true,
    "first_name": "My Helper Bot",
    "username": "my_helper_bot"
  }
}
```

---

## 4. Sending Your First Message (`sendMessage`)

Because of Telegram's anti-spam rules, bots **cannot initiate a direct message** until a user opens the bot chat and presses **Start** (or sends a message).

### Step A: Find your `chat_id`
After messaging your bot inside Telegram, call `getUpdates`:

```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates"
```

Look for `"chat": { "id": XXXXXXXXX }` inside the returned JSON.

### Step B: Call `sendMessage`

```bash
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/sendMessage" \
  -H "Content-Type: application/json" \
  -d '{
    "chat_id": 123456789,
    "text": "Hello from my Telegram bot!"
  }'
```

---

## 5. Programmatic Bot Settings (Bot API 10.5)

Starting in **Bot API 10.5**, bots can update supported configuration settings programmatically via **`setMySettings`**, including:
- Privacy mode
- Inline mode settings
- Group addition permissions
- Forum topic mode in private chats (`has_topic_sidebar`)
- Callback query reception behavior

Bot owners can also invite up to 10 users at once via `https://t.me/botinvite/<bot_username>`.

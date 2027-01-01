# 03. Bot Features, Keyboards, Deep Linking & Formatting

**Primary sources:**
- <https://core.telegram.org/bots/features>
- <https://core.telegram.org/bots/api>

---

## 1. Inline Keyboards vs. Reply Keyboards

- **Custom Reply Keyboards:** Replace the user's on-screen keyboard and post normal text messages into the chat when tapped.
- **Inline Keyboards:** Attached directly underneath a specific message; tapping them triggers an action without cluttering chat history.

### Common Inline Button Types
- **Callback (`callback_data`):** Sends a `CallbackQuery` update to your bot. Always call `answerCallbackQuery` to clear the client's loading spinner (and optionally show a toast or alert).
  - *Bot API 10.5 update:* Callback queries can target buttons via `inline_message_id` instead of `message`.
- **URL (`url`):** Opens an external link (`https://` / `http://`) in the browser after user confirmation.
- **Web App (`web_app`):** Launches a Telegram Mini App right inside Telegram.
- **Switch Inline (`switch_inline_query` / `switch_inline_query_current_chat`):** Lets the user pick a chat and pre-fills `@botname <query>`.
- **Login URL (`login_url`):** Seamless Telegram Login authorization.

---

## 2. Deep Linking

Pass context parameters when opening a bot via a link:

```text
https://t.me/<bot_username>?start=<parameter>
```

- When the user clicks the link and taps **Start**, your bot receives `/start <parameter>`.
- Allowed characters: `A-Z`, `a-z`, `0-9`, `_`, `-` (up to 64 characters; use `base64url` for compact structured payloads).
- Common uses: referrals, onboarding flows, order lookups, and linking Telegram accounts to web accounts.

---

## 3. Text Formatting (`parse_mode`)

Specify `"parse_mode": "HTML"` or `"parse_mode": "MarkdownV2"` in `sendMessage` and related methods.

### HTML Mode (often easiest for dynamic text)
- Bold: `<b>bold</b>` or `<strong>bold</strong>`
- Italic: `<i>italic</i>` or `<em>italic</em>`
- Underline: `<u>underline</u>`
- Strikethrough: `<s>strike</s>`, `<del>strike</del>`
- Spoiler: `<tg-spoiler>secret</tg-spoiler>`
- Inline code: `<code>code</code>`
- Code block: `<pre><code>block</code></pre>`
- Link: `<a href="https://example.com">link</a>`
- User mention: `<a href="tg://user?id=123456789">Name</a>`

> Always HTML-escape untrusted user input (`&`, `<`, `>`) before interpolating it into `HTML` messages.

### MarkdownV2 Mode
- Bold: `*bold*`
- Italic: `_italic_`
- Underline: `__underline__`
- Strikethrough: `~strikethrough~`
- Spoiler: `||spoiler||`
- Inline code: `` `code` ``
- Fenced code block: ```` ```python ... ``` ````
- Link: `[label](https://example.com)`

> Outside formatting entities, MarkdownV2 requires escaping reserved characters with `\`.

---

## 4. Group Privacy Mode

By default, bots added to groups run with **Privacy Mode enabled** and only receive:
- Service messages (joins, leaves, etc.)
- Commands explicitly addressed to the bot (`/cmd@your_bot`)
- General commands (`/start`) only if the bot was the last bot to speak in that group
- Replies to messages sent by the bot
- Messages sent *via* the bot (inline mode)

To read every group message:
- Disable Privacy Mode via `@BotFather` (or `setMySettings` in Bot API 10.5) and re-add the bot to the group, **or**
- Promote the bot to **group administrator** (admins always receive all group messages).

---

## 5. Inline Mode

Inline mode lets users summon your bot in *any* chat by typing `@your_bot <query>` in the input field. Inline bots **do not** see chat history—only the query typed after their username.

---

## 6. Telegram Business Bots

Telegram Business accounts can connect bots to handle incoming private chats and automate workflows on behalf of the account owner, using business connection IDs and scoped permissions granted by the owner.

# 06. Frameworks & Architecture Guide

Quick reference comparing the leading open-source frameworks for building Telegram bots in **TypeScript/JavaScript** and **Python**.

---

## Framework Comparison

| Framework | Language | Architecture | Best Fit |
| :--- | :--- | :--- | :--- |
| **grammY** | TypeScript / JS | Middleware, modular plugins | New TS/JS projects, Node.js, Deno, Cloudflare Workers / edge webhooks |
| **Telegraf** | JS / TS | Middleware (`bot.use`) | Existing Node.js bots or classic middleware style |
| **aiogram** | Python (`asyncio`) | Routers, Dispatcher, built-in FSM | High-load async Python bots and multi-step forms/wizards |
| **python-telegram-bot (PTB)** | Python | Handlers & ApplicationBuilder | Feature-complete, closely tracks latest Bot API releases |

---

## Minimal Quickstart Examples

### 1. TypeScript / Node.js (`grammY`)

```bash
npm install grammy dotenv tsx
```

```ts
import "dotenv/config";
import { Bot, InlineKeyboard } from "grammy";

const bot = new Bot(process.env.TELEGRAM_BOT_TOKEN!);

bot.command("start", async (ctx) => {
  const keyboard = new InlineKeyboard()
    .text("Help", "help")
    .url("Docs", "https://core.telegram.org/bots");

  await ctx.reply("Welcome! Choose an option below.", { reply_markup: keyboard });
});

bot.callbackQuery("help", async (ctx) => {
  await ctx.answerCallbackQuery();
  await ctx.reply("Send /start anytime to reopen this menu.");
});

bot.start();
```

### 2. Python (`aiogram`)

```bash
pip install aiogram python-dotenv
```

```python
import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message

load_dotenv()
dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer("Welcome! Your bot is running.")

async def main() -> None:
    bot = Bot(token=os.environ["TELEGRAM_BOT_TOKEN"])
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Recommended Production Checklist

- Store `TELEGRAM_BOT_TOKEN` and `WEBHOOK_SECRET` strictly in environment variables (never hardcoded or in browser bundles).
- Verify `X-Telegram-Bot-Api-Secret-Token` on webhook routes and return `200 OK` quickly.
- Always call `answerCallbackQuery` when handling inline keyboard taps.
- Handle HTTP `429` responses gracefully by honoring `retry_after`.
- Run **long polling** locally and **HTTPS webhooks** in production (or a Local Bot API Server if uploading/downloading files over 50 MB / 20 MB).
- Note recent **Bot API 10.5** breaking type change: `getMe` returns `BotFullInfo` instead of `User`.

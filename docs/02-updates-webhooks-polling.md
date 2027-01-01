# 02. Updates, Webhooks, Rate Limits & Local Bot API Server

**Primary sources:**
- <https://core.telegram.org/bots/api>
- <https://core.telegram.org/bots/tutorial>

---

## 1. Two Ways to Receive Updates

Telegram offers two **mutually exclusive** mechanisms for receiving `Update` objects:

| Method | Mechanism | Best For |
| :--- | :--- | :--- |
| **Long Polling (`getUpdates`)** | Pull — your server polls Telegram in a loop | Local development, prototypes, environments without a public HTTPS endpoint |
| **Webhooks (`setWebhook`)** | Push — Telegram sends HTTPS `POST` requests to your URL | Production services, serverless/edge functions, low-latency scaling |

> **Mutual exclusivity rule:** You **cannot** call `getUpdates` while a webhook is active. Call `deleteWebhook` (or `setWebhook` with `url: ""`) before switching back to long polling.

---

## 2. Key Update Methods

### `getUpdates` (Long Polling)
- Key parameters: `offset`, `limit`, `timeout`, `allowed_updates`.
- Always pass `offset = last_update_id + 1` so Telegram marks processed updates as confirmed.

### `setWebhook` (Push)
- Key parameters:
  - `url` *(required)* — public **HTTPS** endpoint (standard cloud Bot API requires HTTPS).
  - `secret_token` *(optional, recommended)* — 1–256 chars (`A-Z`, `a-z`, `0-9`, `_`, `-`).
  - `allowed_updates` — filter only the update types your bot handles.
  - `max_connections` — concurrent HTTPS connections from Telegram.
  - `drop_pending_updates` — clear queued updates when switching URLs.
  - `certificate` / `ip_address` — optional custom TLS cert or fixed IP pinning.

### `getWebhookInfo`
- Use for debugging delivery issues, checking `pending_update_count`, and inspecting `last_error_message`.

### `deleteWebhook`
- Removes the configured webhook (`drop_pending_updates` optional) so `getUpdates` works again.

---

## 3. Securing Webhooks with `secret_token`

When you pass `secret_token` to `setWebhook`, Telegram sends the header:

```http
X-Telegram-Bot-Api-Secret-Token: <your_secret_token>
```

On your server:
1. Read `X-Telegram-Bot-Api-Secret-Token` on every incoming webhook `POST`.
2. Compare it using a constant-time comparison against your stored secret (`process.env.WEBHOOK_SECRET`).
3. Reject missing or mismatched requests with HTTP `403 Forbidden`.
4. Return HTTP `200 OK` quickly after accepting or queuing the update so Telegram does not retry duplicates.

---

## 4. Rate Limits & Flood Control

Exact limits can fluctuate dynamically, but general safe operating bounds are:
- **Single user chat:** ~1 message per second.
- **Groups / supergroups:** bursts tolerated up to ~20 messages per minute.
- **Global broadcasts:** keep under ~30 messages per second.
- **Flood control (`429 Too Many Requests`):** inspect `parameters.retry_after` in the JSON response and wait that many seconds before retrying.

---

## 5. Cloud Bot API vs. Local Bot API Server (`tdlib/telegram-bot-api`)

Self-hosting Telegram's open-source Local Bot API Server with `--local` removes cloud bottlenecks for media-heavy or high-concurrency bots:

| Capability | Standard Cloud API (`api.telegram.org`) | Local Bot API Server (`--local`) |
| :--- | :--- | :--- |
| Max download size (`getFile`) | **20 MB** | **Unlimited** (disk-bound) |
| Max upload size | **50 MB** | **2000 MB (2 GB)** |
| `getFile` response | Temporary HTTPS download URL | Absolute local disk `file_path` |
| Uploading files | `multipart/form-data` upload | Local path or `file://` URI |
| Webhooks | Public HTTPS only | HTTP, custom ports, local IPs, up to **100,000** connections |

# aiogram3-bot-template

Production-grade Telegram bot scaffold. Built from patterns I use in a live AI SaaS that processes hundreds of orders per day.

This is **not** a hello-world tutorial — it ships with the boring-but-essential parts that most templates skip:

- **aiogram 3** with Routers and FSM
- **FastAPI webhook** mode (no polling in production)
- **PostgreSQL + SQLAlchemy 2.x** (async-friendly via `asyncio.to_thread`)
- **Middlewares** for rate limiting and ban guards (no flooding from a single user)
- **OpenAI service** wrapper with retries and timeout
- **Graceful error handler** that logs but never crashes the dispatcher
- **Docker Compose** for local dev (Postgres + bot)
- Multi-stage **Dockerfile** under 200MB

## Why this template exists

Every Telegram bot project I see in the wild repeats the same first-week mistakes:

1. Polling in production → bot dies on every server hiccup
2. No rate limiting → one bored user can DOS the bot with `/start` spam
3. Logger doesn't catch handler exceptions → `aiogram` swallows them, you debug blind
4. SQLAlchemy session leaks → 100 connections, Postgres dies
5. No `TelegramForbiddenError` handling in broadcasts → worker crashes on first blocked user

This template fixes all five out of the box.

## Quickstart

```bash
git clone https://github.com/Ralphcode-collab/aiogram3-bot-template
cd aiogram3-bot-template
cp .env.example .env
# fill in BOT_TOKEN and DATABASE_URL
docker compose up -d postgres
pip install -r requirements.txt
python -m bot.main
```

For production, point `WEBHOOK_BASE_URL` at your HTTPS endpoint and the bot switches to webhook mode automatically.

## Project layout

```
bot/
├── main.py            FastAPI app + webhook + lifespan
├── config.py          pydantic-settings config (12-factor)
├── handlers.py        /start, /help, FSM example
├── middlewares.py     RateLimit, BanGuard
├── db.py              SQLAlchemy 2.x models + session
└── openai_service.py  Wrapper with retries
tests/
└── test_smoke.py      Imports + handler dispatch
```

## Key patterns

### Webhook over polling

Polling holds an open HTTP request to Telegram; a single TLS hiccup or `systemctl reload` stops the bot. In webhook mode, Telegram pushes updates and we control retries:

```python
@app.post("/webhook/{token}")
async def webhook(token: str, request: Request):
    if token != settings.bot_token:
        raise HTTPException(403)
    await dp.feed_webhook_update(bot, await request.json())
    return {"ok": True}
```

### Rate limit middleware

Per-user token bucket. 5 messages per 10 seconds is more than humans need; bots get throttled:

```python
class RateLimitMiddleware(BaseMiddleware):
    BUCKET = defaultdict(lambda: deque(maxlen=5))
    async def __call__(self, handler, event, data):
        if not _allowed(event.from_user.id):
            return  # silently drop
        return await handler(event, data)
```

### Ban guard middleware

Reads `is_banned` flag from `user_profiles`. Banned users get a single notice, no further dispatch:

```python
class BanGuardMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        profile = await get_profile(event.from_user.id)
        if profile and profile.is_banned:
            await event.answer("🚫 Заблоковано. Звернись до адміністратора.")
            return
        return await handler(event, data)
```

## What's intentionally not included

- Inline keyboards builder DSL (use `InlineKeyboardMarkup` directly — less magic)
- ORM auto-migration on boot (use Alembic explicitly — never auto-migrate prod)
- Sentry / DataDog (project-specific; add the SDK you actually use)

## License

MIT. Use it however you want.

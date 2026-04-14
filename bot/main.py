"""Entry point: FastAPI app + aiogram dispatcher.

Switches automatically between webhook (production) and polling (dev)
based on whether WEBHOOK_BASE_URL is configured.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from fastapi import FastAPI, HTTPException, Request

from .config import settings
from .db import init_db
from .handlers import router as user_router
from .middlewares import BanGuardMiddleware, RateLimitMiddleware

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("bot")

bot = Bot(
    token=settings.bot_token,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher(storage=MemoryStorage())
dp.message.outer_middleware(RateLimitMiddleware())
dp.callback_query.outer_middleware(RateLimitMiddleware())
dp.message.outer_middleware(BanGuardMiddleware())
dp.callback_query.outer_middleware(BanGuardMiddleware())
dp.include_router(user_router)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.use_webhook:
        url = f"{settings.webhook_base_url.rstrip('/')}{settings.webhook_path}/{settings.bot_token}"
        await bot.set_webhook(url, drop_pending_updates=False)
        log.info("Webhook set to %s", url.replace(settings.bot_token, "***"))
    else:
        await bot.delete_webhook(drop_pending_updates=False)
        log.info("Webhook cleared (polling mode)")
    yield
    await bot.session.close()


app = FastAPI(title="aiogram3-bot-template", lifespan=lifespan)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post(settings.webhook_path + "/{token}")
async def webhook(token: str, request: Request) -> dict[str, bool]:
    if token != settings.bot_token:
        raise HTTPException(status_code=403, detail="invalid webhook token")
    update = await request.json()
    await dp.feed_webhook_update(bot, update)
    return {"ok": True}


async def _polling_main() -> None:
    log.info("Starting long polling for @%s", (await bot.me()).username)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


def main() -> None:
    if settings.use_webhook:
        import uvicorn
        uvicorn.run(
            "bot.main:app",
            host="0.0.0.0",
            port=8080,
            log_level=settings.log_level.lower(),
        )
    else:
        asyncio.run(_polling_main())


if __name__ == "__main__":
    main()

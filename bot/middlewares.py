"""Bot middlewares: per-user rate limit and ban guard.

Both are mounted on the dispatcher in main.py and apply to every Update
including callback queries.
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from .config import settings
from .db import get_profile

_HandlerT = Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]]


class RateLimitMiddleware(BaseMiddleware):
    """Token-bucket-ish rate limit: max 5 events per 10s per user.

    Drops silently on the floor (no error message) so spammers don't get
    feedback loops. Admins listed in ADMIN_IDS bypass the limit entirely.
    """

    WINDOW_SEC: float = 10.0
    MAX_EVENTS: int = 5

    def __init__(self) -> None:
        super().__init__()
        self._buckets: dict[int, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.MAX_EVENTS)
        )

    def _allowed(self, user_id: int) -> bool:
        if user_id in settings.admin_id_set:
            return True
        now = time.monotonic()
        bucket = self._buckets[user_id]
        while bucket and now - bucket[0] > self.WINDOW_SEC:
            bucket.popleft()
        if len(bucket) >= self.MAX_EVENTS:
            return False
        bucket.append(now)
        return True

    async def __call__(
        self,
        handler: _HandlerT,
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)
        if not self._allowed(int(user.id)):
            return None
        return await handler(event, data)


class BanGuardMiddleware(BaseMiddleware):
    """Block all events from users marked is_banned=True in user_profiles.

    Sends one polite notice on the first blocked event, then silent.
    """

    NOTICE: str = "🚫 Ваш доступ обмежено. Зверніться до адміністратора."

    def __init__(self) -> None:
        super().__init__()
        self._noticed: set[int] = set()

    async def __call__(
        self,
        handler: _HandlerT,
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)
        if int(user.id) in settings.admin_id_set:
            return await handler(event, data)
        try:
            profile = await asyncio.to_thread(get_profile, int(user.id))
        except Exception:
            return await handler(event, data)
        if not profile or not profile.is_banned:
            return await handler(event, data)
        if int(user.id) not in self._noticed:
            self._noticed.add(int(user.id))
            if isinstance(event, Message):
                try:
                    await event.answer(self.NOTICE)
                except Exception:
                    pass
            elif isinstance(event, CallbackQuery):
                try:
                    await event.answer(self.NOTICE, show_alert=True)
                except Exception:
                    pass
        return None

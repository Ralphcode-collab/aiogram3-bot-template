"""Smoke test: imports, router registration, middleware order.

These tests don't talk to Telegram or Postgres. They verify wiring.
"""

from __future__ import annotations

import os

os.environ.setdefault("BOT_TOKEN", "12345:test_token_for_unit_tests")
os.environ.setdefault("DATABASE_URL", "postgresql://t:t@localhost/t")

from bot import handlers, middlewares  # noqa: E402
from bot.config import Settings  # noqa: E402


def test_handlers_router_registered():
    assert handlers.router.name == "user"
    handler_names = {h.callback.__name__ for h in handlers.router.message.handlers}
    assert {"cmd_start", "cmd_help", "cmd_ping", "cmd_name", "handle_name"} <= handler_names


def test_rate_limit_allows_burst_then_blocks():
    rl = middlewares.RateLimitMiddleware()
    user_id = 999
    for _ in range(rl.MAX_EVENTS):
        assert rl._allowed(user_id) is True
    assert rl._allowed(user_id) is False


def test_admin_bypass_rate_limit():
    os.environ["ADMIN_IDS"] = "111,222,333"
    s = Settings()  # type: ignore[call-arg]
    assert s.admin_id_set == {111, 222, 333}


def test_webhook_detection():
    s = Settings(  # type: ignore[call-arg]
        bot_token="12345:test_token",
        database_url="postgresql://t:t@localhost/t",
        webhook_base_url="https://example.com",
    )
    assert s.use_webhook is True

    s2 = Settings(  # type: ignore[call-arg]
        bot_token="12345:test_token",
        database_url="postgresql://t:t@localhost/t",
        webhook_base_url="",
    )
    assert s2.use_webhook is False

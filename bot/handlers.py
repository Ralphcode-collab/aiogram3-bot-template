"""User-facing handlers. Add new ones by registering on the router.

Demonstrates the FSM pattern with a tiny "echo my name" flow.
"""

from __future__ import annotations

import asyncio
import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from .db import upsert_profile

router = Router(name="user")
log = logging.getLogger(__name__)


class NameFlow(StatesGroup):
    waiting_for_name = State()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    if message.from_user is None:
        return
    await asyncio.to_thread(
        upsert_profile,
        int(message.from_user.id),
        message.from_user.username,
    )
    await message.answer(
        "👋 Hi! This is the aiogram3-bot-template.\n\n"
        "Try /name to see the FSM example, or /help for the menu."
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Commands:\n"
        "/start — register and say hi\n"
        "/name  — small FSM example (asks your name, echoes it back)\n"
        "/ping  — health check"
    )


@router.message(Command("ping"))
async def cmd_ping(message: Message) -> None:
    await message.answer("pong 🏓")


@router.message(Command("name"))
async def cmd_name(message: Message, state: FSMContext) -> None:
    await state.set_state(NameFlow.waiting_for_name)
    await message.answer("How should I call you?")


@router.message(NameFlow.waiting_for_name, F.text)
async def handle_name(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name or len(name) > 64:
        await message.answer("That doesn't look like a name. Try again.")
        return
    await state.clear()
    await message.answer(f"Nice to meet you, {name}!")


@router.errors()
async def errors_handler(event, exception: Exception) -> bool:
    """Catch-all so handler exceptions don't kill the dispatcher."""
    if isinstance(exception, TelegramAPIError):
        log.warning("Telegram API error: %s", exception)
    else:
        log.exception("Unhandled exception in handler", exc_info=exception)
    return True

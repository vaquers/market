from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update
from sqlalchemy import select

from src.db.base import async_session
from src.db.models import Manager


class AuthMiddleware(BaseMiddleware):
    """Only allow whitelisted managers to interact with the bot."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Update):
            return await handler(event, data)

        # Extract user from any event type
        user = None
        if event.message:
            user = event.message.from_user
        elif event.callback_query:
            user = event.callback_query.from_user

        if user is None:
            return  # skip events without user

        async with async_session() as session:
            result = await session.execute(
                select(Manager).where(
                    Manager.tg_user_id == user.id,
                    Manager.is_active.is_(True),
                )
            )
            manager = result.scalar_one_or_none()

        if manager is None:
            # Silently reject or send denial
            if event.message:
                await event.message.answer("⛔ Нет доступа. Обратитесь к администратору.")
            elif event.callback_query:
                await event.callback_query.answer("⛔ Нет доступа.", show_alert=True)
            return

        # Pass manager to handlers
        data["manager"] = manager
        return await handler(event, data)

"""Startup hooks: ensure initial admins exist in DB."""

import logging

from aiogram import Bot
from sqlalchemy import select

from src.config import settings
from src.db.base import async_session
from src.db.models import Manager, ManagerRole

logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    """Ensure INITIAL_ADMIN_IDS are present in managers table."""
    if not settings.admin_ids:
        return

    async with async_session() as session:
        for tg_id in settings.admin_ids:
            result = await session.execute(
                select(Manager).where(Manager.tg_user_id == tg_id)
            )
            if result.scalar_one_or_none() is None:
                manager = Manager(
                    tg_user_id=tg_id,
                    name=f"Admin {tg_id}",
                    role=ManagerRole.admin,
                    is_active=True,
                )
                session.add(manager)
                logger.info(f"Created initial admin: tg_user_id={tg_id}")

        await session.commit()

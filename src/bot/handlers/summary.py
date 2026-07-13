"""Summary post: auto-rebuilds pinned message with all active devices."""

import logging

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.bot.post_renderer import render_summary_post
from src.config import settings
from src.db.base import async_session
from src.db.models import Device, DeviceStatus, Manager, Setting

logger = logging.getLogger(__name__)
router = Router()


async def _get_summary_message_id() -> int | None:
    async with async_session() as session:
        result = await session.execute(
            select(Setting).where(Setting.key == "summary_message_id")
        )
        setting = result.scalar_one_or_none()
        return int(setting.value) if setting else None


async def _set_summary_message_id(msg_id: int) -> None:
    async with async_session() as session:
        result = await session.execute(
            select(Setting).where(Setting.key == "summary_message_id")
        )
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = str(msg_id)
        else:
            session.add(Setting(key="summary_message_id", value=str(msg_id)))
        await session.commit()


async def _build_summary_text() -> str:
    async with async_session() as session:
        result = await session.execute(
            select(Device)
            .where(Device.status == DeviceStatus.active)
            .options(selectinload(Device.model))
            .order_by(Device.model_id, Device.price_usd)
        )
        devices = list(result.scalars().all())

    # Group by model name
    groups: dict[str, list[Device]] = {}
    for d in devices:
        name = d.model.name
        groups.setdefault(name, []).append(d)

    group_list = [(name, devs) for name, devs in groups.items()]
    return render_summary_post(group_list, site_url=settings.web_base_url)


async def rebuild_summary(bot: Bot) -> None:
    """Rebuild and edit the pinned summary post."""
    msg_id = await _get_summary_message_id()
    if not msg_id:
        logger.warning("No summary_message_id set. Use /summary_init first.")
        return

    text = await _build_summary_text()
    try:
        await bot.edit_message_text(
            text=text,
            chat_id=settings.channel_id,
            message_id=msg_id,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
    except Exception as e:
        logger.error(f"Failed to update summary post: {e}")


@router.message(Command("summary_init"))
async def cmd_summary_init(message: Message, manager: Manager, bot: Bot) -> None:
    """Create initial summary post in channel and save its ID."""
    text = await _build_summary_text()
    try:
        msg = await bot.send_message(
            chat_id=settings.channel_id,
            text=text,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        await _set_summary_message_id(msg.message_id)

        # Try to pin
        try:
            await bot.pin_chat_message(
                chat_id=settings.channel_id,
                message_id=msg.message_id,
                disable_notification=True,
            )
        except Exception:
            pass

        await message.answer(f"✅ Сводный пост создан (id: {msg.message_id}) и закреплён.")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")

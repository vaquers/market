"""Handler for /sold — mark device as sold."""

import logging
import uuid
from datetime import datetime, timezone

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from src.bot.handlers.summary import rebuild_summary
from src.config import settings
from src.db.base import async_session
from src.db.models import AuditLog, Device, DeviceStatus, Manager

logger = logging.getLogger(__name__)
router = Router()

SOLD_PAGE_SIZE = 10


@router.message(Command("sold"))
async def cmd_sold(message: Message, manager: Manager) -> None:
    await _show_sold_list(message, page=0)


async def _show_sold_list(message: Message, page: int) -> None:
    async with async_session() as session:
        result = await session.execute(
            select(Device)
            .where(Device.status == DeviceStatus.active)
            .options(selectinload(Device.model))
            .order_by(Device.created_at.desc())
        )
        devices = list(result.scalars().all())

    if not devices:
        await message.answer("Нет активных устройств.")
        return

    start = page * SOLD_PAGE_SIZE
    page_devices = devices[start : start + SOLD_PAGE_SIZE]

    builder = InlineKeyboardBuilder()
    for d in page_devices:
        storage = "1TB" if d.storage_gb == 1024 else f"{d.storage_gb}"
        label = f"{d.model.short_name} {storage} {d.color} · {int(d.price_usd)} у.е."
        builder.button(text=label, callback_data=f"sold_pick:{d.id}")
    builder.adjust(1)

    # Pagination
    nav = []
    if page > 0:
        nav.append(InlineKeyboardBuilder().button(text="◀️", callback_data=f"sold_page:{page-1}"))
    if start + SOLD_PAGE_SIZE < len(devices):
        nav.append(InlineKeyboardBuilder().button(text="▶️", callback_data=f"sold_page:{page+1}"))

    from aiogram.types import InlineKeyboardButton

    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="◀️", callback_data=f"sold_page:{page-1}"))
    if start + SOLD_PAGE_SIZE < len(devices):
        nav_buttons.append(InlineKeyboardButton(text="▶️", callback_data=f"sold_page:{page+1}"))
    if nav_buttons:
        builder.row(*nav_buttons)

    await message.answer("Выберите проданное устройство:", reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("sold_page:"))
async def on_sold_page(callback: CallbackQuery) -> None:
    page = int(callback.data.split(":", 1)[1])
    await callback.message.delete()
    await _show_sold_list(callback.message, page=page)
    await callback.answer()


@router.callback_query(F.data.startswith("sold_pick:"))
async def on_sold_pick(callback: CallbackQuery) -> None:
    device_id = callback.data.split(":", 1)[1]
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да, продан", callback_data=f"sold_confirm:{device_id}")
    builder.button(text="Отмена", callback_data="sold_cancel")
    builder.adjust(2)
    await callback.message.edit_text("Точно продан?", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data == "sold_cancel")
async def on_sold_cancel(callback: CallbackQuery) -> None:
    await callback.message.edit_text("Отменено.")
    await callback.answer()


@router.callback_query(F.data.startswith("sold_confirm:"))
async def on_sold_confirm(callback: CallbackQuery, manager: Manager, bot: Bot) -> None:
    device_id = uuid.UUID(callback.data.split(":", 1)[1])

    async with async_session() as session:
        result = await session.execute(
            select(Device).where(Device.id == device_id).options(selectinload(Device.model))
        )
        device = result.scalar_one_or_none()
        if not device or device.status != DeviceStatus.active:
            await callback.message.edit_text("⚠️ Устройство уже продано или не найдено.")
            await callback.answer()
            return

        # Mark sold
        device.status = DeviceStatus.sold
        device.sold_at = datetime.now(timezone.utc)

        # Audit
        session.add(AuditLog(
            manager_id=manager.id,
            action="device_sold",
            device_id=device.id,
            payload={"price_usd": float(device.price_usd)},
        ))
        await session.commit()

        channel_msg_id = device.channel_message_id

    # Edit channel post caption
    if channel_msg_id:
        try:
            await bot.edit_message_caption(
                chat_id=settings.channel_id,
                message_id=channel_msg_id,
                caption=f"❌ ПРОДАНО\n\n<s>{int(device.price_usd)} у.е.</s>",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Failed to edit channel post: {e}")
            await callback.message.answer(
                f"⚠️ В БД сохранено, но пост обновить не удалось: {e}\nПовторить вручную."
            )

    await callback.message.edit_text("✅ Отмечено как проданное.")
    await callback.answer()

    # Rebuild summary
    await rebuild_summary(bot)

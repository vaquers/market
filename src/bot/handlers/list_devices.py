"""Handler for /list — show active devices, /drafts — show drafts."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.db.base import async_session
from src.db.models import Device, DeviceStatus, Manager, Model

router = Router()


@router.message(Command("list"))
async def cmd_list(message: Message, manager: Manager) -> None:
    """List active devices with optional model filter."""
    # Show model filter buttons first
    async with async_session() as session:
        result = await session.execute(
            select(Model)
            .where(Model.is_active.is_(True))
            .order_by(Model.sort_order)
        )
        models = list(result.scalars().all())

    builder = InlineKeyboardBuilder()
    builder.button(text="Все", callback_data="list_filter:all")
    for m in models[:20]:
        builder.button(text=m.short_name, callback_data=f"list_filter:{m.id}")
    builder.adjust(3)
    await message.answer("Фильтр по модели:", reply_markup=builder.as_markup())


@router.callback_query(F.data.startswith("list_filter:"))
async def on_list_filter(callback: CallbackQuery) -> None:
    filter_val = callback.data.split(":", 1)[1]

    async with async_session() as session:
        query = (
            select(Device)
            .where(Device.status == DeviceStatus.active)
            .options(selectinload(Device.model))
            .order_by(Device.created_at.desc())
        )
        if filter_val != "all":
            query = query.where(Device.model_id == filter_val)
        result = await session.execute(query)
        devices = list(result.scalars().all())

    if not devices:
        await callback.message.edit_text("Нет активных устройств.")
        await callback.answer()
        return

    lines = []
    for d in devices:
        storage = "1TB" if d.storage_gb == 1024 else f"{d.storage_gb}"
        lines.append(
            f"• {d.model.short_name} {storage} {d.color} — {int(d.price_usd)} у.е. "
            f"({'📤' if d.channel_message_id else '📋'})"
        )

    text = f"<b>Активные ({len(devices)}):</b>\n\n" + "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n..."
    await callback.message.edit_text(text, parse_mode="HTML")
    await callback.answer()


@router.message(Command("drafts"))
async def cmd_drafts(message: Message, manager: Manager) -> None:
    async with async_session() as session:
        result = await session.execute(
            select(Device)
            .where(Device.status == DeviceStatus.draft)
            .options(selectinload(Device.model))
            .order_by(Device.created_at.desc())
            .limit(20)
        )
        devices = list(result.scalars().all())

    if not devices:
        await message.answer("Нет черновиков.")
        return

    lines = []
    for d in devices:
        storage = "1TB" if d.storage_gb == 1024 else f"{d.storage_gb}"
        lines.append(f"• {d.model.short_name} {storage} {d.color} — {int(d.price_usd)} у.е.")

    await message.answer(
        f"<b>Черновики ({len(devices)}):</b>\n\n" + "\n".join(lines),
        parse_mode="HTML",
    )

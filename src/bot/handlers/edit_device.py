"""Handler for /edit — edit active device fields (especially price)."""

import logging
import uuid
from decimal import Decimal

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from src.bot.handlers.summary import rebuild_summary
from src.bot.post_renderer import render_channel_post
from src.config import settings
from src.db.base import async_session
from src.db.models import AuditLog, Device, DeviceStatus, Manager

logger = logging.getLogger(__name__)
router = Router()


class EditFSM(StatesGroup):
    choose_device = State()
    choose_field = State()
    enter_value = State()


@router.message(Command("edit"))
async def cmd_edit(message: Message, state: FSMContext, manager: Manager) -> None:
    await state.clear()
    async with async_session() as session:
        result = await session.execute(
            select(Device)
            .where(Device.status == DeviceStatus.active)
            .options(selectinload(Device.model))
            .order_by(Device.created_at.desc())
            .limit(20)
        )
        devices = list(result.scalars().all())

    if not devices:
        await message.answer("Нет активных устройств для редактирования.")
        return

    builder = InlineKeyboardBuilder()
    for d in devices:
        storage = "1TB" if d.storage_gb == 1024 else f"{d.storage_gb}"
        label = f"{d.model.short_name} {storage} {d.color} · {int(d.price_usd)} у.е."
        builder.button(text=label, callback_data=f"edit_pick:{d.id}")
    builder.adjust(1)

    await state.set_state(EditFSM.choose_device)
    await message.answer("Выберите устройство:", reply_markup=builder.as_markup())


@router.callback_query(EditFSM.choose_device, F.data.startswith("edit_pick:"))
async def on_edit_pick(callback: CallbackQuery, state: FSMContext) -> None:
    device_id = callback.data.split(":", 1)[1]
    await state.update_data(edit_device_id=device_id)
    await state.set_state(EditFSM.choose_field)

    builder = InlineKeyboardBuilder()
    builder.button(text="Цена", callback_data="edit_field:price")
    builder.button(text="АКБ %", callback_data="edit_field:battery")
    builder.button(text="Состояние", callback_data="edit_field:condition")
    builder.button(text="Дефекты", callback_data="edit_field:defects")
    builder.button(text="Отмена", callback_data="edit_field:cancel")
    builder.adjust(2)
    await callback.message.edit_text("Что изменить?", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(EditFSM.choose_field, F.data == "edit_field:cancel")
async def on_edit_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Отменено.")
    await callback.answer()


@router.callback_query(EditFSM.choose_field, F.data.startswith("edit_field:"))
async def on_edit_field(callback: CallbackQuery, state: FSMContext) -> None:
    field = callback.data.split(":", 1)[1]
    await state.update_data(edit_field=field)
    await state.set_state(EditFSM.enter_value)

    prompts = {
        "price": "Введите новую цену (у.е.):",
        "battery": "Введите новый % АКБ (1–100):",
        "condition": "Введите новое состояние (7–10, шаг 0.5):",
        "defects": "Введите дефекты (или 'нет' для очистки):",
    }
    await callback.message.edit_text(prompts.get(field, "Введите значение:"))
    await callback.answer()


@router.message(EditFSM.enter_value)
async def on_edit_value(message: Message, state: FSMContext, manager: Manager, bot: Bot) -> None:
    data = await state.get_data()
    field = data["edit_field"]
    device_id = uuid.UUID(data["edit_device_id"])
    value_text = message.text.strip()

    # Validate
    try:
        if field == "price":
            new_val = int(value_text)
            if new_val <= 0:
                raise ValueError
        elif field == "battery":
            new_val = int(value_text)
            if not 1 <= new_val <= 100:
                raise ValueError
        elif field == "condition":
            new_val = float(value_text)
            if not 7.0 <= new_val <= 10.0:
                raise ValueError
        elif field == "defects":
            new_val = None if value_text.lower() == "нет" else value_text
    except (ValueError, TypeError):
        await message.answer("⚠️ Неверное значение, попробуйте ещё раз.")
        return

    # Update DB
    async with async_session() as session:
        result = await session.execute(
            select(Device).where(Device.id == device_id).options(selectinload(Device.model))
        )
        device = result.scalar_one_or_none()
        if not device:
            await message.answer("Устройство не найдено.")
            await state.clear()
            return

        old_val = getattr(device, {
            "price": "price_usd", "battery": "battery_pct",
            "condition": "condition", "defects": "defects"
        }[field])

        if field == "price":
            device.price_usd = Decimal(str(new_val))
        elif field == "battery":
            device.battery_pct = new_val
        elif field == "condition":
            device.condition = Decimal(str(new_val))
        elif field == "defects":
            device.defects = new_val

        session.add(AuditLog(
            manager_id=manager.id,
            action="device_edited",
            device_id=device.id,
            payload={"field": field, "old": str(old_val), "new": str(new_val)},
        ))
        await session.commit()

        # Update channel post if price changed and post exists
        if field == "price" and device.channel_message_id:
            try:
                new_caption = render_channel_post(device)
                await bot.edit_message_caption(
                    chat_id=settings.channel_id,
                    message_id=device.channel_message_id,
                    caption=new_caption,
                )
            except Exception as e:
                logger.error(f"Failed to edit channel post: {e}")

    await message.answer(f"✅ {field} обновлено: {new_val}")
    await state.clear()

    # Rebuild summary if price changed
    if field == "price":
        await rebuild_summary(bot)

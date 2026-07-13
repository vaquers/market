"""Handler for /managers — admin-only manager management."""

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select

from src.db.base import async_session
from src.db.models import Manager, ManagerRole

router = Router()


class ManagerFSM(StatesGroup):
    add_id = State()
    add_name = State()


@router.message(Command("managers"))
async def cmd_managers(message: Message, manager: Manager, state: FSMContext) -> None:
    if manager.role != ManagerRole.admin:
        await message.answer("⛔ Только для админов.")
        return

    async with async_session() as session:
        result = await session.execute(select(Manager).order_by(Manager.name))
        managers = list(result.scalars().all())

    lines = []
    for m in managers:
        status = "✅" if m.is_active else "❌"
        role = "👑" if m.role == ManagerRole.admin else "👤"
        lines.append(f"{status} {role} {m.name} (tg:{m.tg_user_id})")

    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить менеджера", callback_data="mgr:add")
    builder.button(text="🗑 Деактивировать", callback_data="mgr:deactivate")
    builder.adjust(1)

    await message.answer(
        "<b>Менеджеры:</b>\n\n" + "\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "mgr:add")
async def on_mgr_add(callback: CallbackQuery, state: FSMContext, manager: Manager) -> None:
    if manager.role != ManagerRole.admin:
        await callback.answer("⛔ Только для админов.", show_alert=True)
        return
    await state.set_state(ManagerFSM.add_id)
    await callback.message.edit_text("Введите Telegram user ID нового менеджера:")
    await callback.answer()


@router.message(ManagerFSM.add_id)
async def on_mgr_id(message: Message, state: FSMContext) -> None:
    try:
        tg_id = int(message.text.strip())
    except (ValueError, TypeError):
        await message.answer("⚠️ Введите числовой Telegram ID.")
        return

    await state.update_data(new_tg_id=tg_id)
    await state.set_state(ManagerFSM.add_name)
    await message.answer("Введите имя менеджера:")


@router.message(ManagerFSM.add_name)
async def on_mgr_name(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    name = message.text.strip()

    async with async_session() as session:
        existing = await session.execute(
            select(Manager).where(Manager.tg_user_id == data["new_tg_id"])
        )
        if existing.scalar_one_or_none():
            await message.answer("⚠️ Менеджер с таким ID уже существует.")
            await state.clear()
            return

        session.add(Manager(
            tg_user_id=data["new_tg_id"],
            name=name,
            role=ManagerRole.manager,
            is_active=True,
        ))
        await session.commit()

    await message.answer(f"✅ Менеджер {name} (tg:{data['new_tg_id']}) добавлен.")
    await state.clear()


@router.callback_query(F.data == "mgr:deactivate")
async def on_mgr_deactivate(callback: CallbackQuery, manager: Manager) -> None:
    if manager.role != ManagerRole.admin:
        await callback.answer("⛔", show_alert=True)
        return

    async with async_session() as session:
        result = await session.execute(
            select(Manager).where(Manager.is_active.is_(True), Manager.id != manager.id)
        )
        managers = list(result.scalars().all())

    if not managers:
        await callback.message.edit_text("Нет менеджеров для деактивации.")
        await callback.answer()
        return

    builder = InlineKeyboardBuilder()
    for m in managers:
        builder.button(text=f"{m.name}", callback_data=f"mgr_deact:{m.id}")
    builder.adjust(1)
    await callback.message.edit_text("Кого деактивировать?", reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("mgr_deact:"))
async def on_mgr_deact_confirm(callback: CallbackQuery, manager: Manager) -> None:
    import uuid

    target_id = uuid.UUID(callback.data.split(":", 1)[1])
    async with async_session() as session:
        result = await session.execute(select(Manager).where(Manager.id == target_id))
        target = result.scalar_one_or_none()
        if target:
            target.is_active = False
            await session.commit()
            await callback.message.edit_text(f"✅ {target.name} деактивирован.")
        else:
            await callback.message.edit_text("Не найден.")
    await callback.answer()

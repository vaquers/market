from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from src.db.models import Manager

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, manager: Manager) -> None:
    role_label = "👑 Админ" if manager.role.value == "admin" else "👤 Менеджер"
    await message.answer(
        f"Привет, {manager.name}! ({role_label})\n\n"
        "Команды:\n"
        "/add — добавить устройство\n"
        "/sold — отметить проданным\n"
        "/list — активные устройства\n"
        "/drafts — черновики\n"
        "/edit — редактировать устройство\n"
        "/stats — статистика продаж\n"
        "/rate — курс у.е.\n"
        "/summary_init — создать сводный пост\n"
        "/managers — управление менеджерами (admin)"
    )

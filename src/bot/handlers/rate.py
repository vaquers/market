"""Handler for /rate — show current USD/BYN exchange rate."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select

from src.db.base import async_session
from src.db.models import Manager, Setting

router = Router()


@router.message(Command("rate"))
async def cmd_rate(message: Message, manager: Manager) -> None:
    async with async_session() as session:
        result = await session.execute(
            select(Setting).where(Setting.key == "usd_byn_rate")
        )
        rate_setting = result.scalar_one_or_none()

        result = await session.execute(
            select(Setting).where(Setting.key == "rate_updated_at")
        )
        updated_setting = result.scalar_one_or_none()

    if rate_setting:
        rate = float(rate_setting.value)
        updated = updated_setting.value if updated_setting else "неизвестно"
        await message.answer(
            f"💱 <b>Курс у.е. → BYN</b>\n\n"
            f"1 у.е. = {rate:.4f} BYN\n"
            f"Обновлено: {updated}",
            parse_mode="HTML",
        )
    else:
        await message.answer("⚠️ Курс ещё не загружен. Подождите обновления.")

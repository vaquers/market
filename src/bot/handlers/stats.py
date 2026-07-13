"""Handler for /stats — sales statistics."""

from datetime import datetime, timedelta, timezone

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import func, select

from src.db.base import async_session
from src.db.models import Device, DeviceStatus, Manager

router = Router()


@router.message(Command("stats"))
async def cmd_stats(message: Message, manager: Manager) -> None:
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    async with async_session() as session:
        # Sold this week
        result = await session.execute(
            select(func.count(), func.coalesce(func.avg(Device.price_usd), 0))
            .where(Device.status == DeviceStatus.sold, Device.sold_at >= week_ago)
        )
        week_count, week_avg = result.one()

        # Sold this month
        result = await session.execute(
            select(func.count(), func.coalesce(func.avg(Device.price_usd), 0))
            .where(Device.status == DeviceStatus.sold, Device.sold_at >= month_ago)
        )
        month_count, month_avg = result.one()

        # Average days to sell (last 30 days)
        result = await session.execute(
            select(func.avg(
                func.extract("epoch", Device.sold_at - Device.created_at) / 86400
            ))
            .where(
                Device.status == DeviceStatus.sold,
                Device.sold_at >= month_ago,
                Device.sold_at.isnot(None),
            )
        )
        avg_days = result.scalar() or 0

        # Currently active
        result = await session.execute(
            select(func.count()).where(Device.status == DeviceStatus.active)
        )
        active_count = result.scalar() or 0

    await message.answer(
        f"📊 <b>Статистика</b>\n\n"
        f"<b>За неделю:</b> {week_count} продано, средний чек {int(week_avg)} у.е.\n"
        f"<b>За месяц:</b> {month_count} продано, средний чек {int(month_avg)} у.е.\n"
        f"<b>Среднее время до продажи:</b> {avg_days:.1f} дней\n"
        f"<b>Сейчас активно:</b> {active_count}",
        parse_mode="HTML",
    )

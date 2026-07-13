"""Fetch USD/BYN rate from NBRB API and store in settings."""

import asyncio
import logging
from datetime import datetime, timezone

import httpx
from sqlalchemy import select

from src.config import settings
from src.db.base import async_session
from src.db.models import Setting

logger = logging.getLogger(__name__)


async def fetch_and_store_rate() -> None:
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(settings.nbrb_api_url)
            resp.raise_for_status()
            data = resp.json()
            rate = float(data["Cur_OfficialRate"])
    except Exception as e:
        logger.error(f"Failed to fetch rate from NBRB: {e}")
        return

    async with async_session() as session:
        # Update or insert rate
        result = await session.execute(select(Setting).where(Setting.key == "usd_byn_rate"))
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = str(rate)
        else:
            session.add(Setting(key="usd_byn_rate", value=str(rate)))

        # Update timestamp
        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        result = await session.execute(select(Setting).where(Setting.key == "rate_updated_at"))
        ts_setting = result.scalar_one_or_none()
        if ts_setting:
            ts_setting.value = now_str
        else:
            session.add(Setting(key="rate_updated_at", value=now_str))

        await session.commit()
        logger.info(f"Updated USD/BYN rate: {rate}")


async def rate_update_loop() -> None:
    """Run rate update every 24 hours."""
    while True:
        await fetch_and_store_rate()
        await asyncio.sleep(86400)  # 24h

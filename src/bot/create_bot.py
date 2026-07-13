from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.redis import RedisStorage

from src.bot.handlers import (
    add_device,
    edit_device,
    list_devices,
    managers,
    rate,
    sold,
    start,
    stats,
    summary,
)
from src.bot.middlewares.auth import AuthMiddleware
from src.config import settings


def create_dispatcher() -> Dispatcher:
    storage = RedisStorage.from_url(settings.redis_url)
    dp = Dispatcher(storage=storage)

    # Register auth middleware on outer (update-level)
    dp.update.outer_middleware(AuthMiddleware())

    # Register routers
    dp.include_router(start.router)
    dp.include_router(add_device.router)
    dp.include_router(summary.router)
    dp.include_router(sold.router)
    dp.include_router(edit_device.router)
    dp.include_router(list_devices.router)
    dp.include_router(stats.router)
    dp.include_router(rate.router)
    dp.include_router(managers.router)

    return dp


def create_bot() -> Bot:
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

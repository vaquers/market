"""Bot entrypoint."""

import asyncio
import logging

from src.bot.create_bot import create_bot, create_dispatcher
from src.bot.setup import on_startup

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


async def main() -> None:
    bot = create_bot()
    dp = create_dispatcher()

    dp.startup.register(on_startup)

    logger.info("Bot starting...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

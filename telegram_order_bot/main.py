from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

from .config import Settings
from .db import StoreDB
from .handlers import build_router


def main() -> None:
    load_dotenv()
    try:
        settings = Settings.from_env()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    database = StoreDB(settings.database_path)
    database.seed_products()

    async def run() -> None:
        bot = Bot(token=settings.bot_token)
        dispatcher = Dispatcher(storage=MemoryStorage())
        dispatcher.include_router(build_router(database, settings))
        try:
            await dispatcher.start_polling(bot)
        finally:
            await bot.session.close()

    asyncio.run(run())


if __name__ == "__main__":
    main()

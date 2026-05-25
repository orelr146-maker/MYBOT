"""
Точка входа — Telegram-бот для записи к мастеру по маникюру.
Запуск: python bot.py
"""

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN, DATABASE_PATH
from database.db import Database
from handlers import setup_routers
from middlewares.di import DependencyMiddleware
from services.reminders import ReminderService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        logger.error("Укажите BOT_TOKEN в config.py")
        sys.exit(1)

    # Создаём папку для базы данных
    os.makedirs(os.path.dirname(DATABASE_PATH) or ".", exist_ok=True)

    # ВСТРОЕННЫЙ ПРОКСИ (ВАША НАСТРОЙКА)
    PROXY_URL = "socks5://127.0.0.1:1080"
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        proxy=PROXY_URL  # <-- Эта строка добавляет прокси
    )

    dp = Dispatcher(storage=MemoryStorage())

    # Инициализация БД и сервисов
    db = Database(DATABASE_PATH)
    await db.connect()

    reminders = ReminderService(bot, db)
    reminders.start()
    await reminders.restore_reminders()

    dp.update.middleware(DependencyMiddleware(db, reminders))
    dp.include_router(setup_routers())

    logger.info("Бот запущен (с прокси)")
    try:
        await dp.start_polling(bot)
    finally:
        reminders.shutdown()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

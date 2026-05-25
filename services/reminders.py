"""
Сервис напоминаний за 24 часа до записи (APScheduler).
Задачи сохраняются в БД и восстанавливаются при перезапуске.
"""

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

from config import TIMEZONE
from database.db import Database
from utils.helpers import booking_datetime

logger = logging.getLogger(__name__)

REMINDER_TEXT = (
    "Напоминаем, что вы записаны на наращивание ресниц завтра в {time}. "
    "Ждём вас ❤️"
)


class ReminderService:
    """Планирование и отмена напоминаний."""

    def __init__(self, bot: Bot, db: Database) -> None:
        self.bot = bot
        self.db = db
        self.scheduler = AsyncIOScheduler(timezone=ZoneInfo(TIMEZONE))
        self._started = False

    def start(self) -> None:
        if not self._started:
            self.scheduler.start()
            self._started = True

    def shutdown(self) -> None:
        if self._started:
            self.scheduler.shutdown(wait=False)
            self._started = False

    def _job_id(self, booking_id: int) -> str:
        return f"reminder_{booking_id}"

    def _reminder_run_at(self, work_date: str, slot_time: str) -> datetime | None:
        """
        Время отправки напоминания (за 24 ч до визита).
        None — если до визита меньше 24 часов.
        """
        tz = ZoneInfo(TIMEZONE)
        visit_dt = booking_datetime(work_date, slot_time).replace(tzinfo=tz)
        remind_at = visit_dt - timedelta(hours=24)
        now = datetime.now(tz)
        if remind_at <= now:
            return None
        return remind_at

    async def schedule_reminder(
        self, booking_id: int, user_id: int, work_date: str, slot_time: str
    ) -> str | None:
        """Планирует напоминание. Возвращает job_id или None."""
        remind_at = self._reminder_run_at(work_date, slot_time)
        if remind_at is None:
            return None

        job_id = self._job_id(booking_id)

        self.scheduler.add_job(
            self._send_reminder,
            trigger=DateTrigger(run_date=remind_at),
            id=job_id,
            args=[user_id, slot_time, booking_id],
            replace_existing=True,
        )
        await self.db.update_reminder_job_id(booking_id, job_id)
        logger.info("Напоминание %s запланировано на %s", job_id, remind_at)
        return job_id

    async def cancel_reminder(self, booking_id: int, job_id: str | None = None) -> None:
        """Удаляет задачу напоминания."""
        jid = job_id or self._job_id(booking_id)
        try:
            self.scheduler.remove_job(jid)
        except Exception:
            pass
        await self.db.update_reminder_job_id(booking_id, None)

    async def restore_reminders(self) -> None:
        """Восстанавливает напоминания из БД при старте бота."""
        bookings = await self.db.get_all_future_bookings_with_reminders()
        tz = ZoneInfo(TIMEZONE)
        now = datetime.now(tz)

        for booking in bookings:
            booking_id = booking["id"]
            user_id = booking["user_id"]
            work_date = booking["work_date"]
            slot_time = booking["slot_time"]

            remind_at = self._reminder_run_at(work_date, slot_time)
            if remind_at is None:
                await self.db.update_reminder_job_id(booking_id, None)
                continue

            job_id = self._job_id(booking_id)
            self.scheduler.add_job(
                self._send_reminder,
                trigger=DateTrigger(run_date=remind_at),
                id=job_id,
                args=[user_id, slot_time, booking_id],
                replace_existing=True,
            )
            await self.db.update_reminder_job_id(booking_id, job_id)
            logger.info("Восстановлено напоминание %s на %s", job_id, remind_at)

    async def _send_reminder(
        self, user_id: int, slot_time: str, booking_id: int
    ) -> None:
        """Отправляет напоминание пользователю."""
        # Проверяем, что запись ещё существует
        booking = await self.db.get_user_booking(user_id)
        if not booking or booking["id"] != booking_id:
            return

        text = REMINDER_TEXT.format(time=slot_time)
        try:
            await self.bot.send_message(user_id, text)
        except Exception as e:
            logger.error("Не удалось отправить напоминание %s: %s", user_id, e)

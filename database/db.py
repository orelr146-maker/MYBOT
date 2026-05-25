"""
Модуль работы с SQLite.
Хранит рабочие дни, слоты времени и записи клиентов.
"""

import aiosqlite
from datetime import date, datetime, timedelta
from typing import Any


class Database:
    """Асинхронная обёртка над SQLite."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    async def connect(self) -> None:
        """Создаёт таблицы при первом запуске."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(
                """
                CREATE TABLE IF NOT EXISTS working_days (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    work_date TEXT NOT NULL UNIQUE,
                    is_closed INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS time_slots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    day_id INTEGER NOT NULL,
                    slot_time TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (day_id) REFERENCES working_days(id) ON DELETE CASCADE,
                    UNIQUE(day_id, slot_time)
                );

                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL UNIQUE,
                    slot_id INTEGER NOT NULL UNIQUE,
                    day_id INTEGER NOT NULL,
                    work_date TEXT NOT NULL,
                    slot_time TEXT NOT NULL,
                    client_name TEXT NOT NULL,
                    client_phone TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    reminder_job_id TEXT,
                    FOREIGN KEY (slot_id) REFERENCES time_slots(id),
                    FOREIGN KEY (day_id) REFERENCES working_days(id)
                );
                """
            )
            await db.commit()

    # --- Рабочие дни ---

    async def add_working_day(self, work_date: date) -> bool:
        """Добавляет рабочий день. Возвращает False, если день уже есть."""
        date_str = work_date.isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "INSERT INTO working_days (work_date, is_closed) VALUES (?, 0)",
                    (date_str,),
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def get_working_day(self, work_date: date) -> dict[str, Any] | None:
        date_str = work_date.isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM working_days WHERE work_date = ?", (date_str,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def get_working_day_by_id(self, day_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM working_days WHERE id = ?", (day_id,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def close_day(self, work_date: date) -> bool:
        """Полностью закрывает день для записи."""
        date_str = work_date.isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "UPDATE working_days SET is_closed = 1 WHERE work_date = ?",
                (date_str,),
            )
            await db.commit()
            return cursor.rowcount > 0

    async def open_day(self, work_date: date) -> bool:
        date_str = work_date.isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "UPDATE working_days SET is_closed = 0 WHERE work_date = ?",
                (date_str,),
            )
            await db.commit()
            return cursor.rowcount > 0

    # --- Слоты ---

    async def add_time_slot(self, work_date: date, slot_time: str) -> bool:
        """Добавляет временной слот на указанный день."""
        day = await self.get_working_day(work_date)
        if not day:
            return False
        async with aiosqlite.connect(self.db_path) as db:
            try:
                await db.execute(
                    "INSERT INTO time_slots (day_id, slot_time, is_active) VALUES (?, ?, 1)",
                    (day["id"], slot_time),
                )
                await db.commit()
                return True
            except aiosqlite.IntegrityError:
                return False

    async def remove_time_slot(self, slot_id: int) -> bool:
        """Деактивирует слот (если нет активной записи)."""
        async with aiosqlite.connect(self.db_path) as db:
            # Проверяем, нет ли записи на этот слот
            async with db.execute(
                "SELECT id FROM bookings WHERE slot_id = ?", (slot_id,)
            ) as cursor:
                if await cursor.fetchone():
                    return False
            cursor = await db.execute(
                "UPDATE time_slots SET is_active = 0 WHERE id = ?", (slot_id,)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def delete_time_slot(self, slot_id: int) -> bool:
        """Полностью удаляет свободный слот."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id FROM bookings WHERE slot_id = ?", (slot_id,)
            ) as cursor:
                if await cursor.fetchone():
                    return False
            cursor = await db.execute(
                "DELETE FROM time_slots WHERE id = ?", (slot_id,)
            )
            await db.commit()
            return cursor.rowcount > 0

    async def get_slots_for_day(self, day_id: int, only_free: bool = False) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            query = """
                SELECT ts.*,
                       CASE WHEN b.id IS NOT NULL THEN 1 ELSE 0 END AS is_booked
                FROM time_slots ts
                LEFT JOIN bookings b ON b.slot_id = ts.id
                WHERE ts.day_id = ? AND ts.is_active = 1
            """
            if only_free:
                query += " AND b.id IS NULL"
            query += " ORDER BY ts.slot_time"
            async with db.execute(query, (day_id,)) as cursor:
                rows = await cursor.fetchall()
                return [dict(r) for r in rows]

    async def get_available_dates(
        self, from_date: date, to_date: date
    ) -> list[dict[str, Any]]:
        """Дни с хотя бы одним свободным слотом в диапазоне."""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT DISTINCT wd.id, wd.work_date
                FROM working_days wd
                JOIN time_slots ts ON ts.day_id = wd.id AND ts.is_active = 1
                LEFT JOIN bookings b ON b.slot_id = ts.id
                WHERE wd.is_closed = 0
                  AND wd.work_date >= ?
                  AND wd.work_date <= ?
                  AND b.id IS NULL
                ORDER BY wd.work_date
                """,
                (from_date.isoformat(), to_date.isoformat()),
            ) as cursor:
                return [dict(r) for r in await cursor.fetchall()]

    # --- Записи ---

    async def get_user_booking(self, user_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM bookings WHERE user_id = ?", (user_id,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None

    async def create_booking(
        self,
        user_id: int,
        slot_id: int,
        day_id: int,
        work_date: str,
        slot_time: str,
        client_name: str,
        client_phone: str,
        reminder_job_id: str | None = None,
    ) -> int | None:
        """Создаёт запись. Возвращает id или None при ошибке."""
        now = datetime.now().isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            try:
                cursor = await db.execute(
                    """
                    INSERT INTO bookings
                    (user_id, slot_id, day_id, work_date, slot_time,
                     client_name, client_phone, created_at, reminder_job_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        slot_id,
                        day_id,
                        work_date,
                        slot_time,
                        client_name,
                        client_phone,
                        now,
                        reminder_job_id,
                    ),
                )
                await db.commit()
                return cursor.lastrowid
            except aiosqlite.IntegrityError:
                return None

    async def cancel_booking(self, user_id: int) -> dict[str, Any] | None:
        """Отменяет запись пользователя. Возвращает данные отменённой записи."""
        booking = await self.get_user_booking(user_id)
        if not booking:
            return None
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("DELETE FROM bookings WHERE user_id = ?", (user_id,))
            await db.commit()
        return booking

    async def cancel_booking_by_id(self, booking_id: int) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM bookings WHERE id = ?", (booking_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                booking = dict(row)
            await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
            await db.commit()
        return booking

    async def update_reminder_job_id(
        self, booking_id: int, job_id: str | None
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE bookings SET reminder_job_id = ? WHERE id = ?",
                (job_id, booking_id),
            )
            await db.commit()

    async def get_bookings_for_date(self, work_date: date) -> list[dict]:
        date_str = work_date.isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT b.*, ts.is_active
                FROM bookings b
                JOIN time_slots ts ON ts.id = b.slot_id
                WHERE b.work_date = ?
                ORDER BY b.slot_time
                """,
                (date_str,),
            ) as cursor:
                return [dict(r) for r in await cursor.fetchall()]

    async def get_all_future_bookings_with_reminders(self) -> list[dict]:
        """Все записи с напоминаниями в будущем (для восстановления scheduler)."""
        today = date.today().isoformat()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT * FROM bookings
                WHERE work_date >= ?
                ORDER BY work_date, slot_time
                """,
                (today,),
            ) as cursor:
                return [dict(r) for r in await cursor.fetchall()]

    async def get_schedule_for_date(self, work_date: date) -> dict[str, Any]:
        """Полное расписание на день: слоты + записи."""
        day = await self.get_working_day(work_date)
        if not day:
            return {"day": None, "slots": [], "bookings": []}
        slots = await self.get_slots_for_day(day["id"], only_free=False)
        bookings = await self.get_bookings_for_date(work_date)
        return {"day": day, "slots": slots, "bookings": bookings}

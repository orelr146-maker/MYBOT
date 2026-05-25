"""
Вспомогательные функции форматирования и валидации.
"""

import re
from datetime import date, datetime
from typing import Any

# Русские названия месяцев
MONTHS_RU = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)

WEEKDAYS_RU = (
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье",
)


def format_date_ru(d: date) -> str:
    """Форматирует дату: «15 мая 2026, четверг»."""
    weekday = WEEKDAYS_RU[d.weekday()]
    return f"{d.day} {MONTHS_RU[d.month - 1]} {d.year}, {weekday}"


def format_booking_info(booking: dict[str, Any]) -> str:
    """HTML-сообщение с данными записи."""
    work_date = date.fromisoformat(booking["work_date"])
    return (
        f"<b>📋 Ваша запись</b>\n\n"
        f"📅 <b>Дата:</b> {format_date_ru(work_date)}\n"
        f"🕐 <b>Время:</b> {booking['slot_time']}\n"
        f"👤 <b>Имя:</b> {booking['client_name']}\n"
        f"📞 <b>Телефон:</b> {booking['client_phone']}"
    )


def format_schedule_message(schedule: dict[str, Any], work_date: date) -> str:
    """Расписание на день для админа."""
    day = schedule["day"]
    if not day:
        return f"<b>📅 {format_date_ru(work_date)}</b>\n\nРабочий день не добавлен."

    status = "🔴 <b>Закрыт</b>" if day["is_closed"] else "🟢 <b>Открыт</b>"
    lines = [f"<b>📅 Расписание на {format_date_ru(work_date)}</b>", status, ""]

    bookings_by_slot = {b["slot_id"]: b for b in schedule["bookings"]}

    if not schedule["slots"]:
        lines.append("<i>Слоты не добавлены.</i>")
    else:
        lines.append("<b>Слоты:</b>")
        for slot in schedule["slots"]:
            time_str = slot["slot_time"]
            if slot["id"] in bookings_by_slot:
                b = bookings_by_slot[slot["id"]]
                lines.append(
                    f"  🕐 {time_str} — ✅ <b>{b['client_name']}</b> "
                    f"({b['client_phone']})"
                )
            elif slot.get("is_booked"):
                lines.append(f"  🕐 {time_str} — занято")
            else:
                lines.append(f"  🕐 {time_str} — 🟢 свободно")

    return "\n".join(lines)


def format_schedule_channel_post(
    work_date: date, slot_time: str, client_name: str, client_phone: str
) -> str:
    """Сообщение в канал расписания при новой записи."""
    return (
        f"<b>✨ Новая запись</b>\n\n"
        f"📅 {format_date_ru(work_date)}\n"
        f"🕐 {slot_time}\n"
        f"👤 {client_name}\n"
        f"📞 {client_phone}"
    )


def format_admin_new_booking(
    user_id: int,
    username: str | None,
    work_date: date,
    slot_time: str,
    client_name: str,
    client_phone: str,
) -> str:
    """Уведомление администратору о новой записи."""
    user_link = f"@{username}" if username else f"ID: {user_id}"
    return (
        f"<b>🔔 Новая запись!</b>\n\n"
        f"👤 Клиент: {client_name}\n"
        f"📞 Телефон: {client_phone}\n"
        f"📅 Дата: {format_date_ru(work_date)}\n"
        f"🕐 Время: {slot_time}\n"
        f"💬 Telegram: {user_link} (<code>{user_id}</code>)"
    )


def parse_time(time_str: str) -> str | None:
    """
    Проверяет и нормализует время в формате HH:MM.
    Возвращает нормализованную строку или None.
    """
    time_str = time_str.strip()
    patterns = [
        (r"^(\d{1,2}):(\d{2})$", lambda h, m: f"{int(h):02d}:{m}"),
        (r"^(\d{1,2})\.(\d{2})$", lambda h, m: f"{int(h):02d}:{m}"),
    ]
    for pattern, fmt in patterns:
        match = re.match(pattern, time_str)
        if match:
            h, m = int(match.group(1)), int(match.group(2))
            if 0 <= h <= 23 and 0 <= m <= 59:
                return fmt(str(h), f"{m:02d}")
    return None


def validate_phone(phone: str) -> bool:
    """Простая проверка номера телефона."""
    cleaned = re.sub(r"[\s\-\(\)]", "", phone)
    return bool(re.match(r"^\+?\d{10,15}$", cleaned))


def booking_datetime(work_date: str, slot_time: str) -> datetime:
    """Объединяет дату и время записи."""
    return datetime.strptime(f"{work_date} {slot_time}", "%Y-%m-%d %H:%M")

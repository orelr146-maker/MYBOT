"""
Inline-календарь для выбора даты.
Подсвечивает дни с доступными слотами.
"""

from calendar import monthrange
from datetime import date, timedelta

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

MONTH_NAMES = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)


def _parse_available_dates(available_dates: list[dict]) -> set[str]:
    return {d["work_date"] for d in available_dates}


def booking_calendar_kb(
    year: int,
    month: int,
    available_dates: list[dict],
    min_date: date,
    max_date: date,
    prefix: str = "cal",
) -> InlineKeyboardMarkup:
    """
    Календарь для записи клиента.
    Активны только дни из available_dates в пределах min_date..max_date.
    """
    available = _parse_available_dates(available_dates)
    return _build_calendar(
        year, month, available, min_date, max_date, prefix, allow_unavailable=False
    )


def admin_calendar_kb(
    year: int,
    month: int,
    existing_dates: list[dict] | None = None,
    min_date: date | None = None,
    max_date: date | None = None,
    prefix: str = "admin_cal",
    highlight_existing: bool = True,
) -> InlineKeyboardMarkup:
    """
    Календарь для админа — можно выбрать любой день в диапазоне.
    existing_dates — уже добавленные рабочие дни (помечаются 📌).
    """
    existing = set()
    if existing_dates and highlight_existing:
        existing = {d["work_date"] for d in existing_dates}

    if min_date is None:
        min_date = date.today()
    if max_date is None:
        max_date = min_date + timedelta(days=365)

    return _build_calendar(
        year,
        month,
        existing,
        min_date,
        max_date,
        prefix,
        allow_unavailable=True,
        mark_existing=highlight_existing,
    )


def _build_calendar(
    year: int,
    month: int,
    special_dates: set[str],
    min_date: date,
    max_date: date,
    prefix: str,
    allow_unavailable: bool,
    mark_existing: bool = False,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()

    # Заголовок месяца
    builder.row(
        InlineKeyboardButton(
            text=f"📅 {MONTH_NAMES[month - 1]} {year}",
            callback_data="ignore",
        )
    )

    # Дни недели
    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    builder.row(
        *[InlineKeyboardButton(text=d, callback_data="ignore") for d in weekdays]
    )

    first_weekday, days_in_month = monthrange(year, month)
    # monthrange: понедельник = 0
    day_counter = 1
    rows: list[list[InlineKeyboardButton]] = []
    current_row: list[InlineKeyboardButton] = []

    # Пустые ячейки до первого дня
    for _ in range(first_weekday):
        current_row.append(InlineKeyboardButton(text=" ", callback_data="ignore"))

    while day_counter <= days_in_month:
        current = date(year, month, day_counter)
        date_str = current.isoformat()
        in_range = min_date <= current <= max_date
        is_special = date_str in special_dates

        if in_range and (is_special or allow_unavailable):
            if mark_existing and is_special:
                label = f"📌{day_counter}"
            elif is_special:
                label = str(day_counter)
            else:
                label = str(day_counter)
            callback = f"{prefix}:{date_str}"
            current_row.append(
                InlineKeyboardButton(text=label, callback_data=callback)
            )
        else:
            current_row.append(
                InlineKeyboardButton(text="·", callback_data="ignore")
            )

        if len(current_row) == 7:
            rows.append(current_row)
            current_row = []
        day_counter += 1

    if current_row:
        while len(current_row) < 7:
            current_row.append(InlineKeyboardButton(text=" ", callback_data="ignore"))
        rows.append(current_row)

    for row in rows:
        builder.row(*row)

    # Навигация по месяцам
    prev_month = month - 1
    prev_year = year
    if prev_month < 1:
        prev_month = 12
        prev_year -= 1

    next_month = month + 1
    next_year = year
    if next_month > 12:
        next_month = 1
        next_year += 1

    # Ограничиваем навигацию
    min_month = date(min_date.year, min_date.month, 1)
    max_month = date(max_date.year, max_date.month, 1)
    current_month = date(year, month, 1)

    nav_buttons = []
    if current_month > min_month:
        nav_buttons.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=f"{prefix}_nav:{prev_year}-{prev_month:02d}",
            )
        )
    nav_buttons.append(
        InlineKeyboardButton(text="❌ Отмена", callback_data=f"{prefix}_cancel")
    )
    if current_month < max_month:
        nav_buttons.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=f"{prefix}_nav:{next_year}-{next_month:02d}",
            )
        )
    builder.row(*nav_buttons)

    return builder.as_markup()

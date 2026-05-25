"""Клавиатуры админ-панели."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def admin_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="➕ Добавить рабочий день", callback_data="admin_add_day"),
    )
    builder.row(
        InlineKeyboardButton(text="🕐 Управление слотами", callback_data="admin_slots"),
    )
    builder.row(
        InlineKeyboardButton(text="❌ Отменить запись клиента", callback_data="admin_cancel_booking"),
    )
    builder.row(
        InlineKeyboardButton(text="🔒 Закрыть день", callback_data="admin_close_day"),
    )
    builder.row(
        InlineKeyboardButton(text="📋 Расписание на дату", callback_data="admin_view_schedule"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ В меню", callback_data="main_menu"),
    )
    return builder.as_markup()


def admin_slots_menu_kb(day_id: int) -> InlineKeyboardMarkup:
    """Меню управления слотами конкретного дня."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="➕ Добавить слот",
            callback_data=f"admin_slot_add:{day_id}",
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text="➖ Удалить слот",
            callback_data=f"admin_slot_remove_list:{day_id}",
        ),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin_slots"),
    )
    return builder.as_markup()


def admin_slots_remove_kb(slots: list[dict], day_id: int) -> InlineKeyboardMarkup:
    """Выбор слота для удаления."""
    builder = InlineKeyboardBuilder()
    for slot in slots:
        status = "🔴" if slot.get("is_booked") else "🟢"
        builder.row(
            InlineKeyboardButton(
                text=f"{status} {slot['slot_time']}",
                callback_data=f"admin_slot_del:{slot['id']}:{day_id}",
            )
        )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data=f"admin_slots_day:{day_id}"),
    )
    return builder.as_markup()


def admin_bookings_kb(bookings: list[dict], day_id: int) -> InlineKeyboardMarkup:
    """Список записей для отмены админом."""
    builder = InlineKeyboardBuilder()
    for b in bookings:
        builder.row(
            InlineKeyboardButton(
                text=f"❌ {b['slot_time']} — {b['client_name']}",
                callback_data=f"admin_cancel_bk:{b['id']}",
            )
        )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin_cancel_booking"),
    )
    return builder.as_markup()


def admin_back_kb(callback: str = "admin_panel") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data=callback))
    return builder.as_markup()

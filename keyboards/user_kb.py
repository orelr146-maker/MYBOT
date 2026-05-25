"""Клавиатуры для пользователей."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import CHANNEL_LINK, PORTFOLIO_LINK


def main_menu_kb(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Главное меню."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📅 Записаться", callback_data="book_start"),
    )
    builder.row(
        InlineKeyboardButton(text="📋 Моя запись", callback_data="my_booking"),
    )
    builder.row(
        InlineKeyboardButton(text="💅 Прайсы", callback_data="prices"),
        InlineKeyboardButton(text="🖼 Портфолио", callback_data="portfolio"),
    )
    if is_admin:
        builder.row(
            InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="admin_panel"),
        )
    return builder.as_markup()


def subscription_kb() -> InlineKeyboardMarkup:
    """Кнопки подписки на канал."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="📢 Подписаться", url=CHANNEL_LINK),
    )
    builder.row(
        InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_subscription"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ В меню", callback_data="main_menu"),
    )
    return builder.as_markup()


def portfolio_kb() -> InlineKeyboardMarkup:
    """Кнопка портфолио."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="Смотреть портфолио", url=PORTFOLIO_LINK),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ В меню", callback_data="main_menu"),
    )
    return builder.as_markup()


def time_slots_kb(slots: list[dict], prefix: str = "book_time") -> InlineKeyboardMarkup:
    """Список доступных времён."""
    builder = InlineKeyboardBuilder()
    for slot in slots:
        builder.add(
            InlineKeyboardButton(
                text=f"🕐 {slot['slot_time']}",
                callback_data=f"{prefix}:{slot['id']}",
            )
        )
    builder.adjust(3)
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="book_back_date"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel"),
    )
    return builder.as_markup()


def confirm_booking_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data="book_confirm"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel"),
    )
    return builder.as_markup()


def my_booking_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="❌ Отменить запись", callback_data="cancel_my_booking"),
    )
    builder.row(
        InlineKeyboardButton(text="◀️ В меню", callback_data="main_menu"),
    )
    return builder.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="◀️ В меню", callback_data="main_menu"))
    return builder.as_markup()

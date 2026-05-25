"""
Обработчики записи клиента и отмены своей записи.
"""

from datetime import date, timedelta

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_ID, BOOKING_HORIZON_DAYS, SCHEDULE_CHANNEL_ID
from database.db import Database
from handlers.common import require_subscription
from keyboards.calendar_kb import booking_calendar_kb
from keyboards.user_kb import (
    back_to_menu_kb,
    confirm_booking_kb,
    main_menu_kb,
    my_booking_kb,
    time_slots_kb,
)
from services.reminders import ReminderService
from states.states import BookingStates
from utils.helpers import (
    format_admin_new_booking,
    format_booking_info,
    format_date_ru,
    format_schedule_channel_post,
    validate_phone,
)

router = Router()


def _booking_date_range() -> tuple[date, date]:
    today = date.today()
    return today, today + timedelta(days=BOOKING_HORIZON_DAYS)


@router.callback_query(F.data == "book_start")
async def book_start(
    callback: CallbackQuery, state: FSMContext, bot: Bot, db: Database
) -> None:
    """Начало записи — проверка подписки и активной записи."""
    if not await require_subscription(callback, bot):
        return

    user_id = callback.from_user.id
    existing = await db.get_user_booking(user_id)
    if existing:
        await callback.message.edit_text(
            "<b>⚠️ У вас уже есть активная запись.</b>\n\n"
            "Один пользователь может иметь только одну запись.\n"
            "Отмените текущую запись, чтобы выбрать новую.",
            reply_markup=my_booking_kb(),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    min_d, max_d = _booking_date_range()
    available = await db.get_available_dates(min_d, max_d)
    if not available:
        await callback.message.edit_text(
            "<b>😔 Нет свободных дат для записи.</b>\n\n"
            "Попробуйте позже или свяжитесь с мастером.",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    today = date.today()
    await state.set_state(BookingStates.choosing_date)
    await callback.message.edit_text(
        "<b>📅 Выберите дату записи:</b>",
        reply_markup=booking_calendar_kb(
            today.year, today.month, available, min_d, max_d
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cal_nav:"))
async def book_calendar_nav(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    if await state.get_state() != BookingStates.choosing_date:
        await callback.answer()
        return

    _, ym = callback.data.split(":", 1)
    year, month = map(int, ym.split("-"))
    min_d, max_d = _booking_date_range()
    available = await db.get_available_dates(min_d, max_d)

    await callback.message.edit_reply_markup(
        reply_markup=booking_calendar_kb(year, month, available, min_d, max_d)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cal:"))
async def book_pick_date(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    if await state.get_state() != BookingStates.choosing_date:
        await callback.answer()
        return

    date_str = callback.data.split(":", 1)[1]
    work_date = date.fromisoformat(date_str)
    day = await db.get_working_day(work_date)

    if not day or day["is_closed"]:
        await callback.answer("Этот день недоступен", show_alert=True)
        return

    slots = await db.get_slots_for_day(day["id"], only_free=True)
    if not slots:
        await callback.answer("Нет свободного времени на эту дату", show_alert=True)
        return

    await state.update_data(
        day_id=day["id"],
        work_date=date_str,
    )
    await state.set_state(BookingStates.choosing_time)

    await callback.message.edit_text(
        f"<b>🕐 Выберите время на {format_date_ru(work_date)}:</b>",
        reply_markup=time_slots_kb(slots),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "book_back_date")
async def book_back_to_date(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    min_d, max_d = _booking_date_range()
    available = await db.get_available_dates(min_d, max_d)
    today = date.today()
    await state.set_state(BookingStates.choosing_date)
    await callback.message.edit_text(
        "<b>📅 Выберите дату записи:</b>",
        reply_markup=booking_calendar_kb(
            today.year, today.month, available, min_d, max_d
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("book_time:"))
async def book_pick_time(callback: CallbackQuery, state: FSMContext, db: Database) -> None:
    if await state.get_state() != BookingStates.choosing_time:
        await callback.answer()
        return

    slot_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    day_id = data.get("day_id")

    slots = await db.get_slots_for_day(day_id, only_free=True)
    slot = next((s for s in slots if s["id"] == slot_id), None)
    if not slot:
        await callback.answer("Это время уже занято", show_alert=True)
        return

    await state.update_data(slot_id=slot_id, slot_time=slot["slot_time"])
    await state.set_state(BookingStates.entering_name)

    await callback.message.edit_text(
        "<b>👤 Введите ваше имя:</b>",
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(BookingStates.entering_name)
async def book_enter_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip() if message.text else ""
    if len(name) < 2:
        await message.answer(
            "<b>⚠️ Имя слишком короткое.</b> Введите имя ещё раз:",
            parse_mode="HTML",
        )
        return

    await state.update_data(client_name=name)
    await state.set_state(BookingStates.entering_phone)
    await message.answer(
        "<b>📞 Введите номер телефона:</b>\n"
        "<i>Например: +79001234567</i>",
        parse_mode="HTML",
    )


@router.message(BookingStates.entering_phone)
async def book_enter_phone(message: Message, state: FSMContext) -> None:
    phone = message.text.strip() if message.text else ""
    if not validate_phone(phone):
        await message.answer(
            "<b>⚠️ Некорректный номер.</b> Введите телефон ещё раз:",
            parse_mode="HTML",
        )
        return

    await state.update_data(client_phone=phone)
    data = await state.get_data()
    work_date = date.fromisoformat(data["work_date"])

    summary = (
        f"<b>📋 Подтвердите запись</b>\n\n"
        f"📅 <b>Дата:</b> {format_date_ru(work_date)}\n"
        f"🕐 <b>Время:</b> {data['slot_time']}\n"
        f"👤 <b>Имя:</b> {data['client_name']}\n"
        f"📞 <b>Телефон:</b> {phone}"
    )

    await state.set_state(BookingStates.confirming)
    await message.answer(
        summary,
        reply_markup=confirm_booking_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "book_confirm", BookingStates.confirming)
async def book_confirm(
    callback: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    db: Database,
    reminders: ReminderService,
) -> None:
    data = await state.get_data()
    user_id = callback.from_user.id

    # Повторная проверка: одна запись на пользователя
    if await db.get_user_booking(user_id):
        await state.clear()
        await callback.message.edit_text(
            "<b>⚠️ У вас уже есть запись.</b>",
            reply_markup=main_menu_kb(user_id == ADMIN_ID),
            parse_mode="HTML",
        )
        await callback.answer()
        return

    booking_id = await db.create_booking(
        user_id=user_id,
        slot_id=data["slot_id"],
        day_id=data["day_id"],
        work_date=data["work_date"],
        slot_time=data["slot_time"],
        client_name=data["client_name"],
        client_phone=data["client_phone"],
    )

    if not booking_id:
        await state.clear()
        await callback.message.edit_text(
            "<b>❌ Не удалось записаться.</b>\n"
            "Возможно, время уже занято. Попробуйте снова.",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
        await callback.answer("Слот занят", show_alert=True)
        return

    # Планируем напоминание
    await reminders.schedule_reminder(
        booking_id, user_id, data["work_date"], data["slot_time"]
    )

    work_date = date.fromisoformat(data["work_date"])
    username = callback.from_user.username

    # Уведомление администратору
    admin_text = format_admin_new_booking(
        user_id,
        username,
        work_date,
        data["slot_time"],
        data["client_name"],
        data["client_phone"],
    )
    try:
        await bot.send_message(ADMIN_ID, admin_text, parse_mode="HTML")
    except Exception:
        pass

    # Публикация в канал расписания
    channel_text = format_schedule_channel_post(
        work_date,
        data["slot_time"],
        data["client_name"],
        data["client_phone"],
    )
    try:
        await bot.send_message(
            SCHEDULE_CHANNEL_ID, channel_text, parse_mode="HTML"
        )
    except Exception:
        pass

    await state.clear()
    booking = await db.get_user_booking(user_id)
    await callback.message.edit_text(
        "<b>✅ Вы успешно записаны!</b>\n\n" + format_booking_info(booking),
        reply_markup=my_booking_kb(),
        parse_mode="HTML",
    )
    await callback.answer("Запись подтверждена!")


@router.callback_query(F.data == "book_cancel")
async def book_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "<b>Запись отменена.</b>",
        reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cal_cancel"))
async def cal_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "<b>Запись отменена.</b>",
        reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "my_booking")
async def my_booking(callback: CallbackQuery, db: Database) -> None:
    booking = await db.get_user_booking(callback.from_user.id)
    if not booking:
        await callback.message.edit_text(
            "<b>У вас нет активных записей.</b>",
            reply_markup=back_to_menu_kb(),
            parse_mode="HTML",
        )
    else:
        await callback.message.edit_text(
            format_booking_info(booking),
            reply_markup=my_booking_kb(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.callback_query(F.data == "cancel_my_booking")
async def cancel_my_booking(
    callback: CallbackQuery,
    db: Database,
    reminders: ReminderService,
) -> None:
    user_id = callback.from_user.id
    booking = await db.cancel_booking(user_id)

    if not booking:
        await callback.answer("Записи не найдено", show_alert=True)
        return

    # Удаляем напоминание
    await reminders.cancel_reminder(booking["id"], booking.get("reminder_job_id"))

    await callback.message.edit_text(
        "<b>✅ Ваша запись отменена.</b>\n\n"
        "Слот снова доступен для других клиентов.",
        reply_markup=main_menu_kb(callback.from_user.id == ADMIN_ID),
        parse_mode="HTML",
    )
    await callback.answer("Запись отменена")

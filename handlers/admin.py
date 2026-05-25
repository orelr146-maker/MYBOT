"""
Админ-панель: управление днями, слотами, записями.
Доступ только для ADMIN_ID.
"""

from datetime import date, timedelta

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_ID, BOOKING_HORIZON_DAYS
from database.db import Database
from handlers.common import _is_admin
from keyboards.admin_kb import (
    admin_back_kb,
    admin_bookings_kb,
    admin_menu_kb,
    admin_slots_menu_kb,
    admin_slots_remove_kb,
)
from keyboards.calendar_kb import admin_calendar_kb
from keyboards.user_kb import main_menu_kb
from services.reminders import ReminderService
from states.states import AdminStates
from utils.helpers import format_date_ru, format_schedule_message, parse_time

router = Router()


def _admin_only(user_id: int) -> bool:
    return user_id == ADMIN_ID


@router.callback_query(F.data == "admin_panel")
async def admin_panel(callback: CallbackQuery) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return
    await callback.message.edit_text(
        "<b>⚙️ Админ-панель</b>\n\nВыберите действие:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Добавление рабочего дня ---

@router.callback_query(F.data == "admin_add_day")
async def admin_add_day_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    today = date.today()
    max_d = today + timedelta(days=BOOKING_HORIZON_DAYS)
    await state.set_state(AdminStates.add_day_pick_date)
    await callback.message.edit_text(
        "<b>➕ Добавить рабочий день</b>\n\nВыберите дату:",
        reply_markup=admin_calendar_kb(
            today.year, today.month, min_date=today, max_date=max_d
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("admin_cal:"), AdminStates.add_day_pick_date
)
async def admin_add_day_confirm(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    date_str = callback.data.split(":", 1)[1]
    work_date = date.fromisoformat(date_str)
    added = await db.add_working_day(work_date)

    await state.clear()
    if added:
        text = f"<b>✅ Рабочий день добавлен:</b>\n{format_date_ru(work_date)}"
    else:
        text = f"<b>ℹ️ День уже существует:</b>\n{format_date_ru(work_date)}"

    await callback.message.edit_text(
        text + "\n\nДобавьте временные слоты через «Управление слотами».",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Управление слотами ---

@router.callback_query(F.data == "admin_slots")
async def admin_slots_pick_date(callback: CallbackQuery, state: FSMContext) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    today = date.today()
    max_d = today + timedelta(days=BOOKING_HORIZON_DAYS + 60)
    await state.set_state(AdminStates.slots_pick_date)
    await callback.message.edit_text(
        "<b>🕐 Управление слотами</b>\n\nВыберите рабочий день:",
        reply_markup=admin_calendar_kb(
            today.year,
            today.month,
            min_date=today,
            max_date=max_d,
            highlight_existing=False,
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("admin_cal:"), AdminStates.slots_pick_date
)
async def admin_slots_day_menu(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    date_str = callback.data.split(":", 1)[1]
    work_date = date.fromisoformat(date_str)
    day = await db.get_working_day(work_date)

    if not day:
        added = await db.add_working_day(work_date)
        if added:
            day = await db.get_working_day(work_date)
        else:
            await callback.answer("Ошибка", show_alert=True)
            return

    await state.clear()
    slots = await db.get_slots_for_day(day["id"])
    slots_text = ", ".join(s["slot_time"] for s in slots) if slots else "нет"

    await callback.message.edit_text(
        f"<b>🕐 Слоты на {format_date_ru(work_date)}</b>\n\n"
        f"Текущие слоты: <i>{slots_text}</i>",
        reply_markup=admin_slots_menu_kb(day["id"]),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_slots_day:"))
async def admin_slots_day_back(
    callback: CallbackQuery, db: Database
) -> None:
    day_id = int(callback.data.split(":")[1])
    day = await db.get_working_day_by_id(day_id)
    if not day:
        await callback.answer("День не найден", show_alert=True)
        return

    work_date = date.fromisoformat(day["work_date"])
    slots = await db.get_slots_for_day(day_id)
    slots_text = ", ".join(s["slot_time"] for s in slots) if slots else "нет"

    await callback.message.edit_text(
        f"<b>🕐 Слоты на {format_date_ru(work_date)}</b>\n\n"
        f"Текущие слоты: <i>{slots_text}</i>",
        reply_markup=admin_slots_menu_kb(day_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_slot_add:"))
async def admin_slot_add_start(
    callback: CallbackQuery, state: FSMContext
) -> None:
    day_id = int(callback.data.split(":")[1])
    await state.set_state(AdminStates.slots_enter_time)
    await state.update_data(admin_day_id=day_id)
    await callback.message.edit_text(
        "<b>➕ Введите время слота</b>\n\n"
        "<i>Формат: 10:00 или 14:30</i>",
        reply_markup=admin_back_kb(f"admin_slots_day:{day_id}"),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminStates.slots_enter_time)
async def admin_slot_add_time(
    message: Message, state: FSMContext, db: Database
) -> None:
    if not _admin_only(message.from_user.id):
        return

    slot_time = parse_time(message.text or "")
    if not slot_time:
        await message.answer(
            "<b>⚠️ Неверный формат.</b> Введите время, например 10:00:",
            parse_mode="HTML",
        )
        return

    data = await state.get_data()
    day_id = data["admin_day_id"]
    day = await db.get_working_day_by_id(day_id)
    if not day:
        await state.clear()
        await message.answer("День не найден.")
        return

    work_date = date.fromisoformat(day["work_date"])
    added = await db.add_time_slot(work_date, slot_time)
    await state.clear()

    if added:
        await message.answer(
            f"<b>✅ Слот {slot_time} добавлен</b> на {format_date_ru(work_date)}",
            reply_markup=admin_slots_menu_kb(day_id),
            parse_mode="HTML",
        )
    else:
        await message.answer(
            f"<b>⚠️ Слот {slot_time} уже существует.</b>",
            reply_markup=admin_slots_menu_kb(day_id),
            parse_mode="HTML",
        )


@router.callback_query(F.data.startswith("admin_slot_remove_list:"))
async def admin_slot_remove_list(
    callback: CallbackQuery, db: Database
) -> None:
    day_id = int(callback.data.split(":")[1])
    slots = await db.get_slots_for_day(day_id)
    active_slots = [s for s in slots if s.get("is_active", 1)]

    if not active_slots:
        await callback.answer("Нет слотов для удаления", show_alert=True)
        return

    await callback.message.edit_text(
        "<b>➖ Выберите слот для удаления:</b>\n"
        "🟢 — свободен, 🔴 — занят (удалить нельзя)",
        reply_markup=admin_slots_remove_kb(active_slots, day_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_slot_del:"))
async def admin_slot_delete(callback: CallbackQuery, db: Database) -> None:
    parts = callback.data.split(":")
    slot_id = int(parts[1])
    day_id = int(parts[2])

    deleted = await db.delete_time_slot(slot_id)
    if deleted:
        await callback.answer("Слот удалён")
    else:
        await callback.answer(
            "Нельзя удалить занятый слот", show_alert=True
        )
        return

    day = await db.get_working_day_by_id(day_id)
    work_date = date.fromisoformat(day["work_date"])
    slots = await db.get_slots_for_day(day_id)
    slots_text = ", ".join(s["slot_time"] for s in slots) if slots else "нет"

    await callback.message.edit_text(
        f"<b>🕐 Слоты на {format_date_ru(work_date)}</b>\n\n"
        f"Текущие слоты: <i>{slots_text}</i>",
        reply_markup=admin_slots_menu_kb(day_id),
        parse_mode="HTML",
    )


# --- Отмена записи клиента ---

@router.callback_query(F.data == "admin_cancel_booking")
async def admin_cancel_booking_start(
    callback: CallbackQuery, state: FSMContext
) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    today = date.today()
    max_d = today + timedelta(days=BOOKING_HORIZON_DAYS)
    await state.set_state(AdminStates.cancel_booking_pick_date)
    await callback.message.edit_text(
        "<b>❌ Отмена записи</b>\n\nВыберите дату:",
        reply_markup=admin_calendar_kb(
            today.year, today.month, min_date=today, max_date=max_d
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("admin_cal:"), AdminStates.cancel_booking_pick_date
)
async def admin_cancel_booking_list(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    date_str = callback.data.split(":", 1)[1]
    work_date = date.fromisoformat(date_str)
    bookings = await db.get_bookings_for_date(work_date)

    if not bookings:
        await callback.answer("На эту дату нет записей", show_alert=True)
        return

    day = await db.get_working_day(work_date)
    await state.clear()

    await callback.message.edit_text(
        f"<b>❌ Записи на {format_date_ru(work_date)}</b>\n\nВыберите запись:",
        reply_markup=admin_bookings_kb(bookings, day["id"] if day else 0),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_cancel_bk:"))
async def admin_cancel_booking_confirm(
    callback: CallbackQuery,
    db: Database,
    bot: Bot,
    reminders: ReminderService,
) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    booking_id = int(callback.data.split(":")[1])
    booking = await db.cancel_booking_by_id(booking_id)

    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    await reminders.cancel_reminder(booking["id"], booking.get("reminder_job_id"))

    # Уведомляем клиента
    try:
        await bot.send_message(
            booking["user_id"],
            "<b>ℹ️ Ваша запись была отменена администратором.</b>\n"
            "Слот снова доступен. Вы можете записаться заново.",
            parse_mode="HTML",
        )
    except Exception:
        pass

    await callback.message.edit_text(
        f"<b>✅ Запись отменена</b>\n\n"
        f"👤 {booking['client_name']}\n"
        f"🕐 {booking['slot_time']} — {booking['work_date']}",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer("Запись отменена")


# --- Закрытие дня ---

@router.callback_query(F.data == "admin_close_day")
async def admin_close_day_start(
    callback: CallbackQuery, state: FSMContext
) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    today = date.today()
    max_d = today + timedelta(days=BOOKING_HORIZON_DAYS)
    await state.set_state(AdminStates.close_day_pick_date)
    await callback.message.edit_text(
        "<b>🔒 Закрыть день</b>\n\n"
        "Выбранный день станет недоступен для новых записей:",
        reply_markup=admin_calendar_kb(
            today.year, today.month, min_date=today, max_date=max_d
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("admin_cal:"), AdminStates.close_day_pick_date
)
async def admin_close_day_confirm(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    date_str = callback.data.split(":", 1)[1]
    work_date = date.fromisoformat(date_str)

    day = await db.get_working_day(work_date)
    if not day:
        await db.add_working_day(work_date)

    closed = await db.close_day(work_date)
    await state.clear()

    if closed:
        text = f"<b>🔒 День закрыт:</b>\n{format_date_ru(work_date)}"
    else:
        text = f"<b>⚠️ Не удалось закрыть день.</b>"

    await callback.message.edit_text(text, reply_markup=admin_menu_kb(), parse_mode="HTML")
    await callback.answer()


# --- Просмотр расписания ---

@router.callback_query(F.data == "admin_view_schedule")
async def admin_view_schedule_start(
    callback: CallbackQuery, state: FSMContext
) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    today = date.today()
    max_d = today + timedelta(days=BOOKING_HORIZON_DAYS)
    await state.set_state(AdminStates.view_schedule_pick_date)
    await callback.message.edit_text(
        "<b>📋 Расписание на дату</b>\n\nВыберите день:",
        reply_markup=admin_calendar_kb(
            today.year, today.month, min_date=today, max_date=max_d
        ),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(
    F.data.startswith("admin_cal:"), AdminStates.view_schedule_pick_date
)
async def admin_view_schedule_show(
    callback: CallbackQuery, state: FSMContext, db: Database
) -> None:
    date_str = callback.data.split(":", 1)[1]
    work_date = date.fromisoformat(date_str)
    schedule = await db.get_schedule_for_date(work_date)
    await state.clear()

    text = format_schedule_message(schedule, work_date)
    await callback.message.edit_text(
        text,
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# --- Навигация календаря админа ---

@router.callback_query(F.data.startswith("admin_cal_nav:"))
async def admin_calendar_nav(callback: CallbackQuery, state: FSMContext) -> None:
    if not _admin_only(callback.from_user.id):
        await callback.answer()
        return

    current_state = await state.get_state()
    if not current_state:
        await callback.answer()
        return

    _, ym = callback.data.split(":", 1)
    year, month = map(int, ym.split("-"))
    today = date.today()
    max_d = today + timedelta(days=BOOKING_HORIZON_DAYS + 60)

    await callback.message.edit_reply_markup(
        reply_markup=admin_calendar_kb(
            year, month, min_date=today, max_date=max_d
        )
    )
    await callback.answer()


@router.callback_query(F.data == "admin_cal_cancel")
async def admin_cal_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "<b>⚙️ Админ-панель</b>",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# Игнорируем пустые кнопки календаря
@router.callback_query(F.data == "ignore")
async def ignore_callback(callback: CallbackQuery) -> None:
    await callback.answer()

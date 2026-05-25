"""FSM-состояния бота."""

from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    """Состояния процесса записи клиента."""

    choosing_date = State()
    choosing_time = State()
    entering_name = State()
    entering_phone = State()
    confirming = State()


class AdminStates(StatesGroup):
    """Состояния админ-панели."""

    # Добавление рабочего дня
    add_day_pick_date = State()

    # Управление слотами
    slots_pick_date = State()
    slots_enter_time = State()

    # Отмена записи клиента
    cancel_booking_pick_date = State()
    cancel_booking_pick_booking = State()

    # Закрытие дня
    close_day_pick_date = State()

    # Просмотр расписания
    view_schedule_pick_date = State()

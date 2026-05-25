"""
Общие обработчики: /start, главное меню, прайсы, портфолио, подписка.
"""

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import ADMIN_ID
from keyboards.user_kb import (
    back_to_menu_kb,
    main_menu_kb,
    portfolio_kb,
    subscription_kb,
)
from services.subscription import check_subscription

router = Router()

WELCOME_TEXT = (
    "<b>💅 Добро пожаловать!</b>\n\n"
    "Я бот для записи к мастеру по маникюру.\n"
    "Выберите действие в меню ниже:"
)

PRICES_TEXT = (
    "<b>💅 Прайс-лист</b>\n\n"
    "Френчик — <b>150₽</b>\n"
    "Квадратик — <b>800₽</b>"
)

SUBSCRIPTION_REQUIRED = (
    "Для записи необходимо подписаться на канал"
)


def _is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        WELCOME_TEXT,
        reply_markup=main_menu_kb(is_admin=_is_admin(message.from_user.id)),
        parse_mode="HTML",
    )


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        WELCOME_TEXT,
        reply_markup=main_menu_kb(is_admin=_is_admin(message.from_user.id)),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        WELCOME_TEXT,
        reply_markup=main_menu_kb(is_admin=_is_admin(callback.from_user.id)),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "prices")
async def cb_prices(callback: CallbackQuery) -> None:
    """Прайсы — без FSM."""
    await callback.message.edit_text(
        PRICES_TEXT,
        reply_markup=back_to_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "portfolio")
async def cb_portfolio(callback: CallbackQuery) -> None:
    """Портфолио — без FSM."""
    await callback.message.edit_text(
        "<b>🖼 Портфолио</b>\n\nНажмите кнопку ниже, чтобы посмотреть работы:",
        reply_markup=portfolio_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "check_subscription")
async def cb_check_subscription(callback: CallbackQuery, bot: Bot) -> None:
    """Повторная проверка подписки."""
    subscribed = await check_subscription(bot, callback.from_user.id)
    if subscribed:
        await callback.message.edit_text(
            "<b>✅ Подписка подтверждена!</b>\n\nТеперь вы можете записаться.",
            reply_markup=main_menu_kb(is_admin=_is_admin(callback.from_user.id)),
            parse_mode="HTML",
        )
        await callback.answer("Подписка подтверждена!")
    else:
        await callback.message.edit_text(
            SUBSCRIPTION_REQUIRED,
            reply_markup=subscription_kb(),
            parse_mode="HTML",
        )
        await callback.answer("Вы ещё не подписаны на канал", show_alert=True)


async def require_subscription(callback: CallbackQuery, bot: Bot) -> bool:
    """
    Проверяет подписку. Если не подписан — показывает экран подписки.
    Возвращает True, если доступ разрешён.
    """
    if await check_subscription(bot, callback.from_user.id):
        return True
    await callback.message.edit_text(
        SUBSCRIPTION_REQUIRED,
        reply_markup=subscription_kb(),
        parse_mode="HTML",
    )
    await callback.answer()
    return False

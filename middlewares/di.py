"""Middleware для передачи db и reminders в обработчики."""

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from database.db import Database
from services.reminders import ReminderService


class DependencyMiddleware(BaseMiddleware):
    def __init__(self, db: Database, reminders: ReminderService) -> None:
        self.db = db
        self.reminders = reminders

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["db"] = self.db
        data["reminders"] = self.reminders
        return await handler(event, data)

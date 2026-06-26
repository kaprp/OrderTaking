from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, Update
from typing import Callable, Dict, Any, Awaitable

class ExecutionShieldMiddleware(BaseMiddleware):
    def __init__(self, allowed_commands: set[str], allowed_keywords: set[str]):
        self.allowed_commands = allowed_commands
        self.allowed_keywords = allowed_keywords
        super().__init__()

    async def __call__(
        self,
        handler: Callable[[Update, Dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: Dict[str, Any]
    ) -> Any:
        
        # Правило 1: Разрешены только строго определенные типы событий (Message и CallbackQuery)
        if not event.message and not event.callback_query:
            return None

        # Обработка текстовых событий и команд
        if event.message:
            msg: Message = event.message

            # Текстовый контент строго ограничен. Картинки, локации, стикеры без вызова меню сбрасываются
            if not msg.text:
                return None

            text = msg.text.strip()

            # Правило 2 и 3: Взаимодействие только через команды (/start) или спец-слова (Меню, Корзина)
            is_command = text.startswith("/") and text.split()[0] in self.allowed_commands
            is_keyword = text in self.allowed_keywords

            if not is_command and not is_keyword:
                # Если пользователь пишет "привет", флудит или шлет мусор — событие полностью игнорируется
                return None

        # Обработка нажатий на инлайн-меню (CallbackQuery)
        if event.callback_query:
            cb: CallbackQuery = event.callback_query
            if not cb.data:
                return None

        # Если событие валидно, передаем его на выполнение в хэндлеры
        return await handler(event, data)

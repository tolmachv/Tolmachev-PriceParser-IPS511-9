from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


class Menu(StatesGroup):
    waiting = State()


keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [
            KeyboardButton(text="➕ Добавить товар"),
            KeyboardButton(text="📦 Мои товары"),
        ],
        [
            KeyboardButton(text="🔍 Проверить цену"),
            KeyboardButton(text="📊 История цен"),
        ],
        [
            KeyboardButton(text="🗑 Удалить товар"),
            KeyboardButton(text="ℹ️ Помощь"),
        ],
        [
            KeyboardButton(text="Отмена"),
        ],
    ],
    resize_keyboard=True,
)

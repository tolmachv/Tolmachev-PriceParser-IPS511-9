import asyncio
import logging
import os
from contextlib import suppress
from decimal import InvalidOperation

import requests
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dotenv import load_dotenv
from sqlalchemy.exc import SQLAlchemyError

from price_tracker.menu import Menu, keyboard
from price_tracker.monitor import Monitor
from price_tracker.parser import ProductInfo, ProductParser
from price_tracker.repository import ProductRepository

dp = Dispatcher()
dp.message.filter(F.chat.type == "private")

parser = ProductParser()
repo = ProductRepository()


async def get_info(message: Message, url: str) -> ProductInfo | None:
    try:
        return await asyncio.to_thread(parser.get_product_info, url)
    except ValueError as error:
        await message.answer(str(error))
    except requests.RequestException, InvalidOperation:
        await message.answer("Не удалось получить цену товара")

    return None


def get_id(command: CommandObject) -> int | None:
    try:
        product_id = int(command.args or "")

        if 0 < product_id <= 2147483647:
            return product_id
    except ValueError:
        pass

    return None


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()

    user = message.from_user

    if user is None:
        return

    try:
        await asyncio.to_thread(repo.register, user.id, user.username)
    except SQLAlchemyError:
        logging.exception("Ошибка регистрации")
        await message.answer("Не удалось подключиться к базе")
        return

    await message.answer(
        "Привет! 👋\n\n"
        "Я помогу тебе следить за ценами на товары.\n\n"
        "Добавь ссылку на товар, а когда цена изменится, "
        "я пришлю уведомление.\n\n"
        "Выбери нужное действие в меню.",
        reply_markup=keyboard,
    )


@dp.message(Command("help"))
@dp.message(F.text == "ℹ️ Помощь")
async def help_command(message: Message, state: FSMContext) -> None:
    await state.clear()

    await message.answer(
        "Как пользоваться ботом?\n\n"
        "1. Добавь ссылку на товар.\n"
        "2. Бот сохранит его и будет проверять цену.\n"
        "3. При изменении цены придёт уведомление.\n\n"
        "Также можно посмотреть историю цен или удалить товар.\n\n"
        "Пока поддерживается books.toscrape.com",
        reply_markup=keyboard,
    )


@dp.message(Command("check"))
async def check(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()

    if not command.args:
        await message.answer("Отправь /check и ссылку")
        return

    url = command.args.strip()
    info = await get_info(message, url)

    if info is None:
        return

    await message.answer(
        f"Товар: {info.name}\nЦена: {info.price} {info.currency}\nСсылка: {url}"
    )


@dp.message(Command("add"))
async def add(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()

    user = message.from_user

    if user is None:
        return

    if not command.args:
        await message.answer("Отправь /add и ссылку")
        return

    url = command.args.strip()

    if len(url) > 2048:
        await message.answer("Слишком длинная ссылка")
        return

    info = await get_info(message, url)

    if info is None:
        return

    try:
        product_id = await asyncio.to_thread(
            repo.add_product,
            user.id,
            user.username,
            url,
            info,
        )
    except SQLAlchemyError:
        logging.exception("Ошибка добавления товара")
        await message.answer("Не удалось сохранить товар")
        return

    if product_id is None:
        await message.answer("Этот товар уже добавлен")
        return

    await message.answer(
        f"Товар добавлен! ✅\n\n"
        f"ID: {product_id}\n"
        f"Название: {info.name}\n"
        f"Цена: {info.price} {info.currency}\n\n"
        "Сообщу тебе, когда цена изменится."
    )


@dp.message(Command("list"))
@dp.message(F.text == "📦 Мои товары")
async def products(message: Message, state: FSMContext) -> None:
    await state.clear()

    user = message.from_user

    if user is None:
        return

    try:
        items = await asyncio.to_thread(repo.get_products, user.id)
    except SQLAlchemyError:
        logging.exception("Ошибка получения товаров")
        await message.answer("Не удалось получить товары")
        return

    if not items:
        await message.answer("У тебя пока нет товаров")
        return

    for i in range(0, len(items), 10):
        lines = ["📦 Твои товары:\n"]

        for product in items[i : i + 10]:
            lines.append(
                f"ID: {product.id}\n"
                f"{product.name}\n"
                f"Цена: {product.current_price} "
                f"{product.currency}\n"
            )

        await message.answer("\n".join(lines))


@dp.message(Command("remove"))
async def remove(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()

    user = message.from_user
    product_id = get_id(command)

    if user is None:
        return

    if product_id is None:
        await message.answer("Укажи правильный ID товара")
        return

    try:
        removed = await asyncio.to_thread(repo.remove_product, user.id, product_id)
    except SQLAlchemyError:
        logging.exception("Ошибка удаления товара")
        await message.answer("Не удалось удалить товар")
        return

    if removed:
        await message.answer("Товар удалён")
    else:
        await message.answer("Товар не найден")


@dp.message(Command("history"))
async def history(message: Message, command: CommandObject, state: FSMContext) -> None:
    await state.clear()

    user = message.from_user
    product_id = get_id(command)

    if user is None:
        return

    if product_id is None:
        await message.answer("Укажи правильный ID товара")
        return

    try:
        items = await asyncio.to_thread(repo.get_history, user.id, product_id)
    except SQLAlchemyError:
        logging.exception("Ошибка получения истории")
        await message.answer("Не удалось получить историю")
        return

    if not items:
        await message.answer("История не найдена")
        return

    lines = ["📊 История цен:\n"]

    for item in items:
        date = item.checked_at.strftime("%d.%m.%Y %H:%M")
        lines.append(f"{date} UTC: {item.price}")

    await message.answer("\n".join(lines))


@dp.message(F.text == "➕ Добавить товар")
async def add_button(message: Message, state: FSMContext) -> None:
    await state.set_state(Menu.waiting)
    await state.update_data(action="add")
    await message.answer("Отправь ссылку на товар")


@dp.message(F.text == "🔍 Проверить цену")
async def check_button(message: Message, state: FSMContext) -> None:
    await state.set_state(Menu.waiting)
    await state.update_data(action="check")
    await message.answer("Отправь ссылку на товар")


@dp.message(F.text == "📊 История цен")
async def history_button(message: Message, state: FSMContext) -> None:
    await state.set_state(Menu.waiting)
    await state.update_data(action="history")
    await message.answer("Введи ID товара из списка")


@dp.message(F.text == "🗑 Удалить товар")
async def remove_button(message: Message, state: FSMContext) -> None:
    await state.set_state(Menu.waiting)
    await state.update_data(action="remove")
    await message.answer("Введи ID товара, который хочешь удалить")


@dp.message(Command("cancel"))
@dp.message(F.text == "Отмена")
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Действие отменено", reply_markup=keyboard)


@dp.message(Menu.waiting)
async def menu_input(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Отправь текстовое сообщение")
        return

    data = await state.get_data()
    action = data.get("action")

    command = CommandObject(
        command=action or "",
        args=message.text.strip(),
    )

    await state.clear()

    if action == "add":
        await add(message, command, state)
    elif action == "check":
        await check(message, command, state)
    elif action == "history":
        await history(message, command, state)
    elif action == "remove":
        await remove(message, command, state)


async def main() -> None:
    load_dotenv()

    token = os.getenv("BOT_TOKEN")

    if not token:
        raise RuntimeError("Укажи BOT_TOKEN в файле .env")

    logging.basicConfig(level=logging.INFO)

    interval = int(os.getenv("CHECK_INTERVAL", "1800"))

    if interval <= 0:
        raise ValueError("Интервал должен быть больше нуля")

    bot = Bot(token=token)
    monitor = Monitor(repo, parser)

    task = asyncio.create_task(monitor.run(bot, interval))

    try:
        await dp.start_polling(bot, close_bot_session=False)
    finally:
        task.cancel()

        with suppress(asyncio.CancelledError):
            await task

        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())

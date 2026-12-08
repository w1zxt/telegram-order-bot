from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

from .config import Settings
from .db import StoreDB
from .keyboards import (
    cart_keyboard,
    catalog_keyboard,
    main_menu,
    phone_request_keyboard,
    product_keyboard,
)
from .money import format_price
from .product_commands import parse_add_product_command
from .validation import normalize_phone_number


def order_status_label(status: str) -> str:
    labels = {
        "pending": "Ожидает подтверждения",
        "accepted": "Принят продавцом",
        "completed": "Выполнен",
        "cancelled": "Отменён",
    }
    return labels.get(status, status)


class Checkout(StatesGroup):
    name = State()
    phone = State()
    note = State()


def build_router(db: StoreDB, settings: Settings) -> Router:
    router = Router()

    def is_admin(user_id: int) -> bool:
        return user_id in settings.admin_ids

    @router.message(CommandStart())
    async def start(message: Message) -> None:
        await message.answer(
            f"Добро пожаловать в {settings.store_name}! Откройте магазин и выберите товары.",
            reply_markup=main_menu(settings.webapp_url),
        )

    @router.callback_query(F.data == "catalog")
    async def show_catalog(callback: CallbackQuery) -> None:
        products = db.list_products()
        if not products:
            await callback.message.edit_text("Каталог пока пуст. Загляните позже.")
        else:
            await callback.message.edit_text(
                f"{settings.store_name} — каталог:",
                reply_markup=catalog_keyboard(products, settings.currency),
            )
        await callback.answer()

    @router.callback_query(F.data.startswith("product:"))
    async def show_product(callback: CallbackQuery) -> None:
        product_id = int(callback.data.split(":", 1)[1])
        product = db.get_product(product_id)
        if not product:
            await callback.answer("Этот товар недоступен.", show_alert=True)
            return
        text = (
            f"{product['name']}\n\n{product['description']}\n\n"
            f"Цена: {format_price(product['price_minor'], settings.currency)}"
        )
        await callback.message.edit_text(text, reply_markup=product_keyboard(product_id))
        await callback.answer()

    @router.callback_query(F.data.startswith("add:"))
    async def add_product(callback: CallbackQuery) -> None:
        product_id = int(callback.data.split(":", 1)[1])
        try:
            db.add_to_cart(callback.from_user.id, product_id)
        except ValueError as exc:
            await callback.answer(str(exc), show_alert=True)
            return
        await callback.answer("Добавлено в корзину.")

    @router.callback_query(F.data == "cart")
    async def show_cart(callback: CallbackQuery) -> None:
        items = db.get_cart(callback.from_user.id)
        if not items:
            await callback.message.edit_text("Корзина пуста.", reply_markup=cart_keyboard([]))
            await callback.answer()
            return
        lines = [
            f"• {item['name']} × {item['quantity']} — "
            f"{format_price(item['subtotal_minor'], settings.currency)}"
            for item in items
        ]
        total = sum(item["subtotal_minor"] for item in items)
        await callback.message.edit_text(
            "Ваша корзина:\n" + "\n".join(lines) + f"\n\nИтого: {format_price(total, settings.currency)}",
            reply_markup=cart_keyboard(items),
        )
        await callback.answer()

    @router.callback_query(F.data.startswith("qty:"))
    async def change_quantity(callback: CallbackQuery) -> None:
        _, product_id, delta = callback.data.split(":")
        db.adjust_cart(callback.from_user.id, int(product_id), int(delta))
        items = db.get_cart(callback.from_user.id)
        if not items:
            await callback.message.edit_text("Корзина пуста.", reply_markup=cart_keyboard([]))
        else:
            lines = [
                f"• {item['name']} × {item['quantity']} — "
                f"{format_price(item['subtotal_minor'], settings.currency)}"
                for item in items
            ]
            total = sum(item["subtotal_minor"] for item in items)
            await callback.message.edit_text(
                "Ваша корзина:\n" + "\n".join(lines) + f"\n\nИтого: {format_price(total, settings.currency)}",
                reply_markup=cart_keyboard(items),
            )
        await callback.answer()

    @router.callback_query(F.data == "clear_cart")
    async def clear_cart(callback: CallbackQuery) -> None:
        db.clear_cart(callback.from_user.id)
        await callback.message.edit_text("Корзина очищена.", reply_markup=cart_keyboard([]))
        await callback.answer()

    @router.callback_query(F.data == "noop")
    async def noop(callback: CallbackQuery) -> None:
        await callback.answer()

    @router.callback_query(F.data == "checkout")
    async def begin_checkout(callback: CallbackQuery, state: FSMContext) -> None:
        if not db.get_cart(callback.from_user.id):
            await callback.answer("Корзина пуста.", show_alert=True)
            return
        await state.set_state(Checkout.name)
        await callback.message.answer("Оформление заказа\n\nКак вас зовут?")
        await callback.answer()

    @router.message(Checkout.name)
    async def checkout_name(message: Message, state: FSMContext) -> None:
        name = (message.text or "").strip()
        if len(name) < 2 or len(name) > 80:
            await message.answer("Введите имя длиной от 2 до 80 символов.")
            return
        await state.update_data(customer_name=name)
        await state.set_state(Checkout.phone)
        await message.answer(
            "Поделитесь номером телефона кнопкой ниже или введите его вручную.",
            reply_markup=phone_request_keyboard(),
        )

    @router.message(Checkout.phone)
    async def checkout_phone(message: Message, state: FSMContext) -> None:
        if message.contact and message.contact.user_id not in (None, message.from_user.id):
            await message.answer("Пожалуйста, отправьте свой номер телефона или введите его вручную.")
            return
        raw_phone = message.contact.phone_number if message.contact else (message.text or "")
        try:
            phone = normalize_phone_number(raw_phone)
        except ValueError:
            await message.answer("Отправьте корректный номер телефона или воспользуйтесь кнопкой.")
            return
        await state.update_data(phone=phone)
        await state.set_state(Checkout.note)
        await message.answer(
            "Добавьте адрес или комментарий к доставке либо отправьте дефис (-), чтобы пропустить.",
            reply_markup=ReplyKeyboardRemove(),
        )

    @router.message(Checkout.note)
    async def checkout_note(message: Message, state: FSMContext, bot: Bot) -> None:
        note = (message.text or "").strip()
        if note == "-":
            note = ""
        if len(note) > 500:
            await message.answer("Комментарий должен быть не длиннее 500 символов.")
            return
        data = await state.get_data()
        user = message.from_user
        try:
            order = db.create_order(
                user_id=user.id,
                username=user.username or "",
                customer_name=data["customer_name"],
                phone=data["phone"],
                note=note,
            )
        except ValueError as exc:
            await state.clear()
            await message.answer(str(exc), reply_markup=main_menu(settings.webapp_url))
            return

        item_lines = [
            f"• {item['name']} × {item['quantity']} — "
            f"{format_price(item['price_minor'] * item['quantity'], settings.currency)}"
            for item in order["items"]
        ]
        admin_text = (
            f"Новый заказ #{order['id']}\n"
            f"Покупатель: {order['customer_name']}\n"
            f"Телефон: {order['phone']}\n"
            f"Telegram ID: {user.id}\n"
            f"Товары:\n" + "\n".join(item_lines) +
            f"\nИтого: {format_price(order['total_minor'], settings.currency)}\n"
            f"Комментарий: {order['note'] or '—'}"
        )
        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(admin_id, admin_text)
            except TelegramAPIError:
                continue

        await state.clear()
        await message.answer(
            f"Спасибо! Заказ #{order['id']} отправлен магазину. "
            "Администратор свяжется с вами для подтверждения.",
            reply_markup=main_menu(settings.webapp_url),
        )

    @router.message(Command("cancel"))
    async def cancel_checkout(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer("Оформление заказа отменено.", reply_markup=main_menu(settings.webapp_url))

    @router.message(Command("orders"))
    async def admin_orders(message: Message) -> None:
        if not is_admin(message.from_user.id):
            await message.answer("Эта команда доступна только администраторам магазина.")
            return
        orders = db.list_orders()
        if not orders:
            await message.answer("Заказов пока нет.")
            return
        lines = [
            f"#{order['id']} · {order['customer_name']} · "
            f"{format_price(order['total_minor'], settings.currency)} · {order_status_label(order['status'])}"
            for order in orders
        ]
        await message.answer("Последние заказы:\n" + "\n".join(lines))

    @router.message(Command("status"))
    async def admin_status(message: Message) -> None:
        if not is_admin(message.from_user.id):
            await message.answer("Эта команда доступна только администраторам магазина.")
            return
        parts = (message.text or "").split()
        if len(parts) != 3:
            await message.answer("Использование: /status ID pending|accepted|completed|cancelled")
            return
        try:
            order_id = int(parts[1])
            updated = db.update_order_status(order_id, parts[2].lower())
        except ValueError as exc:
            await message.answer(str(exc))
            return
        if not updated:
            await message.answer(f"Заказ #{order_id} не найден.")
            return
        await message.answer(f"Статус заказа #{order_id} изменён на {order_status_label(updated['status'])}.")
        try:
            await message.bot.send_message(
                updated["user_id"],
                f"Обновление: статус вашего заказа #{order_id} — {order_status_label(updated['status'])}.",
            )
        except TelegramAPIError:
            pass

    @router.message(Command("addproduct"))
    async def admin_add_product(message: Message) -> None:
        if not is_admin(message.from_user.id):
            await message.answer("Эта команда доступна только администраторам магазина.")
            return
        raw = (message.text or "").partition(" ")[2]
        try:
            name, price_minor, description, category, image_url = parse_add_product_command(raw)
            product_id = db.add_product(
                name,
                price_minor,
                description,
                category=category,
                image_url=image_url,
            )
        except ValueError as exc:
            await message.answer(str(exc))
            return
        await message.answer(f"Товар добавлен. ID: {product_id}.")

    return router

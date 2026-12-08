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
from .money import format_price, parse_price_minor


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
            f"Welcome to {settings.store_name}! Browse the catalog or open your cart.",
            reply_markup=main_menu(),
        )

    @router.callback_query(F.data == "catalog")
    async def show_catalog(callback: CallbackQuery) -> None:
        products = db.list_products()
        if not products:
            await callback.message.edit_text("The catalog is empty. Please check back later.")
        else:
            await callback.message.edit_text(
                f"{settings.store_name} — catalog:",
                reply_markup=catalog_keyboard(products, settings.currency),
            )
        await callback.answer()

    @router.callback_query(F.data.startswith("product:"))
    async def show_product(callback: CallbackQuery) -> None:
        product_id = int(callback.data.split(":", 1)[1])
        product = db.get_product(product_id)
        if not product:
            await callback.answer("This product is unavailable.", show_alert=True)
            return
        text = (
            f"{product['name']}\n\n{product['description']}\n\n"
            f"Price: {format_price(product['price_minor'], settings.currency)}"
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
        await callback.answer("Added to cart.")

    @router.callback_query(F.data == "cart")
    async def show_cart(callback: CallbackQuery) -> None:
        items = db.get_cart(callback.from_user.id)
        if not items:
            await callback.message.edit_text("Your cart is empty.", reply_markup=cart_keyboard([]))
            await callback.answer()
            return
        lines = [
            f"• {item['name']} × {item['quantity']} — "
            f"{format_price(item['subtotal_minor'], settings.currency)}"
            for item in items
        ]
        total = sum(item["subtotal_minor"] for item in items)
        await callback.message.edit_text(
            "Your cart:\n" + "\n".join(lines) + f"\n\nTotal: {format_price(total, settings.currency)}",
            reply_markup=cart_keyboard(items),
        )
        await callback.answer()

    @router.callback_query(F.data.startswith("qty:"))
    async def change_quantity(callback: CallbackQuery) -> None:
        _, product_id, delta = callback.data.split(":")
        db.adjust_cart(callback.from_user.id, int(product_id), int(delta))
        items = db.get_cart(callback.from_user.id)
        if not items:
            await callback.message.edit_text("Your cart is empty.", reply_markup=cart_keyboard([]))
        else:
            lines = [
                f"• {item['name']} × {item['quantity']} — "
                f"{format_price(item['subtotal_minor'], settings.currency)}"
                for item in items
            ]
            total = sum(item["subtotal_minor"] for item in items)
            await callback.message.edit_text(
                "Your cart:\n" + "\n".join(lines) + f"\n\nTotal: {format_price(total, settings.currency)}",
                reply_markup=cart_keyboard(items),
            )
        await callback.answer()

    @router.callback_query(F.data == "clear_cart")
    async def clear_cart(callback: CallbackQuery) -> None:
        db.clear_cart(callback.from_user.id)
        await callback.message.edit_text("Cart cleared.", reply_markup=cart_keyboard([]))
        await callback.answer()

    @router.callback_query(F.data == "noop")
    async def noop(callback: CallbackQuery) -> None:
        await callback.answer()

    @router.callback_query(F.data == "checkout")
    async def begin_checkout(callback: CallbackQuery, state: FSMContext) -> None:
        if not db.get_cart(callback.from_user.id):
            await callback.answer("Your cart is empty.", show_alert=True)
            return
        await state.set_state(Checkout.name)
        await callback.message.answer("Checkout\n\nWhat is your name?")
        await callback.answer()

    @router.message(Checkout.name)
    async def checkout_name(message: Message, state: FSMContext) -> None:
        name = (message.text or "").strip()
        if len(name) < 2 or len(name) > 80:
            await message.answer("Please enter a name between 2 and 80 characters.")
            return
        await state.update_data(customer_name=name)
        await state.set_state(Checkout.phone)
        await message.answer(
            "Share your phone number with the button below, or type it manually.",
            reply_markup=phone_request_keyboard(),
        )

    @router.message(Checkout.phone)
    async def checkout_phone(message: Message, state: FSMContext) -> None:
        if message.contact and message.contact.user_id not in (None, message.from_user.id):
            await message.answer("Please share your own phone number or type it manually.")
            return
        phone = message.contact.phone_number if message.contact else (message.text or "").strip()
        if len(phone) < 5 or len(phone) > 40:
            await message.answer("Please send a valid phone number or use the share button.")
            return
        await state.update_data(phone=phone)
        await state.set_state(Checkout.note)
        await message.answer(
            "Add a delivery note or address, or send a dash (-) to skip.",
            reply_markup=ReplyKeyboardRemove(),
        )

    @router.message(Checkout.note)
    async def checkout_note(message: Message, state: FSMContext, bot: Bot) -> None:
        note = (message.text or "").strip()
        if note == "-":
            note = ""
        if len(note) > 500:
            await message.answer("Please keep the note under 500 characters.")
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
            await message.answer(str(exc), reply_markup=main_menu())
            return

        item_lines = [
            f"• {item['name']} × {item['quantity']} — "
            f"{format_price(item['price_minor'] * item['quantity'], settings.currency)}"
            for item in order["items"]
        ]
        admin_text = (
            f"New order #{order['id']}\n"
            f"Customer: {order['customer_name']}\n"
            f"Phone: {order['phone']}\n"
            f"Telegram ID: {user.id}\n"
            f"Items:\n" + "\n".join(item_lines) +
            f"\nTotal: {format_price(order['total_minor'], settings.currency)}\n"
            f"Note: {order['note'] or '—'}"
        )
        for admin_id in settings.admin_ids:
            try:
                await bot.send_message(admin_id, admin_text)
            except TelegramAPIError:
                continue

        await state.clear()
        await message.answer(
            f"Thank you! Your order #{order['id']} has been sent to the store. "
            "An administrator will contact you to confirm it.",
            reply_markup=main_menu(),
        )

    @router.message(Command("cancel"))
    async def cancel_checkout(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer("Checkout cancelled.", reply_markup=main_menu())

    @router.message(Command("orders"))
    async def admin_orders(message: Message) -> None:
        if not is_admin(message.from_user.id):
            await message.answer("This command is for store administrators only.")
            return
        orders = db.list_orders()
        if not orders:
            await message.answer("No orders yet.")
            return
        lines = [
            f"#{order['id']} · {order['customer_name']} · "
            f"{format_price(order['total_minor'], settings.currency)} · {order['status']}"
            for order in orders
        ]
        await message.answer("Recent orders:\n" + "\n".join(lines))

    @router.message(Command("status"))
    async def admin_status(message: Message) -> None:
        if not is_admin(message.from_user.id):
            await message.answer("This command is for store administrators only.")
            return
        parts = (message.text or "").split()
        if len(parts) != 3:
            await message.answer("Usage: /status ORDER_ID pending|accepted|completed|cancelled")
            return
        try:
            order_id = int(parts[1])
            updated = db.update_order_status(order_id, parts[2].lower())
        except ValueError as exc:
            await message.answer(str(exc))
            return
        if not updated:
            await message.answer(f"Order #{order_id} was not found.")
            return
        await message.answer(f"Order #{order_id} status updated to {updated['status']}.")
        try:
            await message.bot.send_message(
                updated["user_id"],
                f"Update: your order #{order_id} is now {updated['status']}.",
            )
        except TelegramAPIError:
            pass

    @router.message(Command("addproduct"))
    async def admin_add_product(message: Message) -> None:
        if not is_admin(message.from_user.id):
            await message.answer("This command is for store administrators only.")
            return
        raw = (message.text or "").partition(" ")[2]
        parts = [part.strip() for part in raw.split("|", 2)]
        if len(parts) != 3:
            await message.answer("Usage: /addproduct NAME | PRICE | DESCRIPTION")
            return
        try:
            product_id = db.add_product(parts[0], parse_price_minor(parts[1]), parts[2])
        except ValueError as exc:
            await message.answer(str(exc))
            return
        await message.answer(f"Product added with ID {product_id}.")

    return router

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo

from .money import format_price


def main_menu(webapp_url: str | None = None) -> InlineKeyboardMarkup:
    if webapp_url:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Открыть магазин", web_app=WebAppInfo(url=webapp_url))]
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🛍 Каталог", callback_data="catalog")],
            [InlineKeyboardButton(text="🛒 Корзина", callback_data="cart")],
        ]
    )


def catalog_keyboard(products: list[dict], currency: str) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{item['name']} · {format_price(item['price_minor'], currency)}",
                callback_data=f"product:{item['id']}",
            )
        ]
        for item in products
    ]
    rows.append([InlineKeyboardButton(text="🛒 Корзина", callback_data="cart")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_keyboard(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ В корзину", callback_data=f"add:{product_id}")],
            [InlineKeyboardButton(text="← Каталог", callback_data="catalog")],
        ]
    )


def cart_keyboard(items: list[dict]) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        rows.append(
            [
                InlineKeyboardButton(text="−", callback_data=f"qty:{item['id']}:-1"),
                InlineKeyboardButton(text=f"{item['name']} × {item['quantity']}", callback_data="noop"),
                InlineKeyboardButton(text="+", callback_data=f"qty:{item['id']}:1"),
            ]
        )
    if items:
        rows.append([InlineKeyboardButton(text="✅ Оформить заказ", callback_data="checkout")])
        rows.append([InlineKeyboardButton(text="🗑 Очистить корзину", callback_data="clear_cart")])
    rows.append([InlineKeyboardButton(text="← Каталог", callback_data="catalog")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def phone_request_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Поделиться номером", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )

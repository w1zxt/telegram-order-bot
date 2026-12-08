from __future__ import annotations

from typing import Any, Protocol

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from .money import format_price


class OrderNotifier(Protocol):
    async def notify(self, order: dict[str, Any]) -> None: ...


class TelegramOrderNotifier:
    def __init__(self, bot: Bot, admin_ids: frozenset[int], currency: str):
        self.bot = bot
        self.admin_ids = admin_ids
        self.currency = currency

    async def notify(self, order: dict[str, Any]) -> None:
        item_lines = [
            f"• {item['name']} × {item['quantity']} — "
            f"{format_price(item['price_minor'] * item['quantity'], self.currency)}"
            for item in order["items"]
        ]
        message = (
            f"New Mini App order #{order['id']}\n"
            f"Customer: {order['customer_name']}\n"
            f"Phone: {order['phone']}\n"
            f"Telegram ID: {order['user_id']}\n"
            f"Items:\n" + "\n".join(item_lines) +
            f"\nTotal: {format_price(order['total_minor'], self.currency)}\n"
            f"Note: {order['note'] or '—'}"
        )
        for admin_id in self.admin_ids:
            try:
                await self.bot.send_message(admin_id, message)
            except TelegramAPIError:
                continue

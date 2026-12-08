# Telegram Order Bot

**Portfolio:** [https://w1zxt.github.io/](https://w1zxt.github.io/)

**A small Telegram storefront with a product catalog, cart and admin order workflow.**

![Telegram Order Bot preview illustration](docs/preview.svg)

Built with Python, aiogram 3 and SQLite. Customers browse products, add items to a cart and submit an order request. Administrators receive order notifications and can update order status from Telegram.

## Features

- Product catalog with name, description, price and active/inactive state.
- Per-user cart with quantity controls.
- Checkout flow for customer name, contact phone and delivery note/address.
- SQLite storage; database is created automatically.
- Admin notifications and commands to list orders, change status and add products.
- Sample products are inserted on first launch.
- No payment gateway is connected. Orders are requests for manual follow-up.
- No bot token or secrets are committed.

## Quick start

Python 3.11+, a Telegram bot token from [@BotFather](https://t.me/BotFather).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e .
cp .env.example .env
```

On Windows use `copy .env.example .env`. Edit `.env` and set:

- `BOT_TOKEN` — token from BotFather.
- `ADMIN_IDS` — comma-separated numeric Telegram user IDs, for example `123456789,987654321`.
- `DATABASE_PATH` — optional SQLite file path.

Start the bot:

```bash
telegram-order-bot
```

## Customer flow

1. Send `/start` to open the store.
2. Browse the catalog and add products to the cart.
3. Open the cart and choose Checkout.
4. Enter a name, phone number and optional delivery note.
5. The bot creates an order and notifies configured administrators.

## Admin commands

- `/orders` — show recent orders.
- `/status ORDER_ID pending|accepted|completed|cancelled` — update an order.
- `/addproduct NAME | PRICE | DESCRIPTION` — add a product (price uses the configured currency).

Only IDs listed in `ADMIN_IDS` can run admin commands. Do not share your bot token.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## Safety and limitations

- This is a starter storefront, not a production payment system.
- Payments, shipping-provider integrations, refunds, tax calculations and web-based admin are not included.
- Store only the customer details required to fulfil an order. Restrict access to the bot and database.
- Back up the SQLite database regularly.
- Never commit `.env`, bot tokens, customer exports or production database files.

## Русский

Telegram Order Bot — Telegram-магазин на Python, aiogram 3 и SQLite. Покупатель открывает каталог, добавляет товары в корзину и отправляет заявку на заказ. Администратор получает уведомление и управляет статусами заказов командами бота.

Запуск: создайте бота через @BotFather, скопируйте `.env.example` в `.env`, заполните `BOT_TOKEN` и `ADMIN_IDS`, установите зависимости командой `pip install -e .` и выполните `telegram-order-bot`.

Команды администратора: `/orders`, `/status ID pending|accepted|completed|cancelled`, `/addproduct Название | Цена | Описание`. Админ-доступ ограничен Telegram ID из `ADMIN_IDS`.

Важно: оплата не подключена. Бот собирает заявки, а оплату и выполнение заказа продавец согласует вручную. Не публикуйте токен и не храните лишние персональные данные.

## License

MIT — see [LICENSE](LICENSE).

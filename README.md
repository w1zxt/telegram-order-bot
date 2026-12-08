# Telegram Order Bot · ShopBot Mini App

**Portfolio project by [w1zxt](https://github.com/w1zxt).**

A Telegram storefront with two ways to shop: the original inline-keyboard bot flow and a responsive React Mini App that opens inside Telegram.

## What it does

- Product catalog with search, categories, descriptions, prices and optional images.
- Per-user cart with quantity controls and server-side totals.
- Checkout requests with customer name, phone and optional delivery note.
- Customer order history with status updates.
- Telegram administrator notifications and commands.
- Signed Telegram Mini App authentication verified on the backend.
- SQLite storage with an idempotent migration for catalog category and image fields.
- Local browser preview with demo products; checkout is only enabled in Telegram.

**Payments are not integrated.** The first version submits an order request for manual confirmation by the seller.

## Architecture

- **Mini App:** React, Vite, TypeScript.
- **API:** FastAPI.
- **Telegram bot:** aiogram 3.
- **Database:** SQLite.
- **Tests:** pytest, Vitest.
- **Quality checks:** Ruff, GitHub Actions, npm audit.

The API server serves `frontend/dist` from the same origin when the production build exists. This keeps the Mini App and authenticated API same-origin and avoids a permissive CORS configuration. Run the bot and API as separate processes against the same persistent SQLite database.

## Requirements

- Python 3.11 or newer.
- Node.js 22 or newer and npm.
- A Telegram bot token from [@BotFather](https://t.me/BotFather).
- A public HTTPS URL for Telegram Mini App use.

## Quick start

Create and activate a virtual environment, then install the project:

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell
.venv\\Scripts\\Activate.ps1

pip install -e ".[dev]"
```

Copy `.env.example` to `.env` and set at least:

- `BOT_TOKEN` — token from BotFather.
- `ADMIN_IDS` — comma-separated Telegram numeric user IDs.
- `DATABASE_PATH` — persistent SQLite file path.
- `CURRENCY` — ISO currency code, default `RUB`.
- `WEBAPP_URL` — leave blank for the original inline menu; set the public HTTPS Mini App URL to show the Mini App launch button.

Build the frontend:

```bash
cd frontend
cp .env.example .env
npm ci
npm test -- --run
npm run build
cd ..
```

On Windows use `copy .env.example .env` instead of `cp`.

Start the API server and Telegram bot in separate terminals:

```bash
telegram-order-api
```

```bash
telegram-order-bot
```

The API serves the built Mini App at `/` and exposes `/api/health`. The bot opens the Mini App when `WEBAPP_URL` is configured; otherwise it keeps the original catalog/cart inline-keyboard menu.

## Local frontend development

Start the API server, then run Vite in another terminal:

```bash
cd frontend
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:8000`. Opening the Vite URL in a normal browser shows a sample catalog and a demo cart. Demo data is in-memory only; order submission requires a real Telegram Web App session.

For an end-to-end Telegram test, expose the app through a trusted HTTPS development tunnel and configure that HTTPS URL in BotFather and `WEBAPP_URL`. Do not expose a production bot token or customer database while testing.

## Telegram Mini App setup

See [docs/mini-app-setup.md](docs/mini-app-setup.md) for the full HTTPS, BotFather, environment and deployment checklist.

## Customer flow

1. Open the bot and tap **Open Shop** (or use the legacy catalog button).
2. Browse products, search or filter by category.
3. Add items to the cart and adjust quantities.
4. Enter a name, phone number and optional note.
5. Submit the order request.
6. The seller receives a Telegram notification and confirms the order manually.

## Administrator commands

- `/orders` — show recent orders.
- `/status ORDER_ID pending|accepted|completed|cancelled` — update an order and notify the customer.
- `/addproduct NAME | PRICE | DESCRIPTION | CATEGORY | IMAGE_URL` — add a product. Category and image URL are optional; the original three-field syntax remains supported.

Only Telegram IDs in `ADMIN_IDS` can run administrator commands. Product image URLs must use HTTPS; insecure HTTP image links are rejected.

## API endpoints

Customer endpoints require the `X-Telegram-Init-Data` header and derive the user ID from the server-verified Telegram payload.

- `GET /api/health`
- `GET /api/me`
- `GET /api/products?q=&category=`
- `GET /api/categories`
- `GET /api/cart`
- `POST /api/cart/items`
- `PATCH /api/cart/items/{product_id}`
- `DELETE /api/cart`
- `POST /api/orders`
- `GET /api/orders`

## Tests and checks

From the repository root:

```bash
ruff check .
pytest
```

For the frontend:

```bash
cd frontend
npm ci
npm audit --audit-level=moderate
npm test -- --run
npm run build
```

GitHub Actions runs the Python test suite on Python 3.11, 3.12 and 3.13, and runs frontend tests, the production build and dependency audit.

## Security and limitations

- The backend verifies Telegram `initData` signatures and freshness; it never trusts `initDataUnsafe` or a user ID supplied by the browser.
- Cart and order queries are scoped to the verified Telegram user ID.
- Administrator permissions are checked server-side in the bot.
- Keep `BOT_TOKEN` only in the backend `.env`; never add it to `VITE_*` variables or frontend bundles.
- Use HTTPS for Telegram Mini Apps and keep the SQLite database on persistent, access-controlled storage.
- The first version does not process payments, refunds, tax calculations or shipping-provider integrations.
- Do not commit `.env`, tokens, production databases or real customer exports.

## License

MIT — see [LICENSE](LICENSE).

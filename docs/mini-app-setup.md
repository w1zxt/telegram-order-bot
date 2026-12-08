# ShopBot Mini App setup

This guide deploys the React Mini App and FastAPI API on one HTTPS origin. The Telegram bot runs as a separate process.

## 1. Create the Telegram bot

1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Copy the bot token into the backend `.env` as `BOT_TOKEN`.
3. Add your numeric Telegram user ID to `ADMIN_IDS`.
4. In BotFather, configure the bot's Main Mini App or menu button URL to the public HTTPS URL where ShopBot will be served.

Do not put the bot token in the frontend or in any `VITE_*` variable.

## 2. Configure the backend

Copy the root `.env.example` to `.env` and configure:

```dotenv
BOT_TOKEN=...
ADMIN_IDS=123456789
DATABASE_PATH=data/orders.sqlite3
STORE_NAME=My Store
CURRENCY=RUB
WEBAPP_URL=https://shop.example.com
API_HOST=0.0.0.0
API_PORT=8000
```

Use a persistent directory for `DATABASE_PATH`. The bot and API process must access the same database file. Keep the file private and back it up.

## 3. Build the Mini App

From the repository root:

```bash
cd frontend
cp .env.example .env
npm ci
npm test -- --run
npm run build
cd ..
```

Keep `VITE_API_BASE_URL` empty when the frontend and API share one origin. Set `VITE_CURRENCY` to the same value as backend `CURRENCY`.

The Vite build is written to `frontend/dist`. The API entry point serves that build from `/` and serves static assets from `/assets` when the directory exists.

## 4. Start both processes

Start the API server:

```bash
telegram-order-api
```

Start the Telegram bot in a separate process:

```bash
telegram-order-bot
```

The API health check is available at:

```text
https://shop.example.com/api/health
```

Put a TLS-terminating reverse proxy such as Nginx or a managed HTTPS ingress in front of Uvicorn. Forward requests to the configured API host and port, preserve the `Host` header and the `X-Forwarded-Proto` header, and do not expose the Uvicorn port directly to the public internet.

Set `WEBAPP_URL` and the BotFather Mini App URL to the same public HTTPS origin.

## 5. Local development

Run the API on port 8000:

```bash
telegram-order-api
```

In another terminal:

```bash
cd frontend
npm run dev
```

Vite proxies `/api` requests to `http://127.0.0.1:8000`. Opening the Vite address in an ordinary browser shows a local sample catalog and an in-memory demo cart. It does not authenticate a Telegram user and cannot submit an order.

To test the actual Telegram Mini App flow, use a test bot and a trusted HTTPS development tunnel. Configure the tunnel URL in both BotFather and `WEBAPP_URL`. Never expose production tokens or a real customer database to a development tunnel.

## 6. Authentication and data boundaries

- The frontend sends Telegram's raw `window.Telegram.WebApp.initData` in the `X-Telegram-Init-Data` header.
- FastAPI verifies the HMAC signature and `auth_date` with the bot token on every customer API request.
- The backend derives the user ID from the verified payload. A browser-supplied user ID is never used for ownership.
- Cart and order history are scoped to that verified user ID.
- Administrator commands are restricted to Telegram IDs listed in `ADMIN_IDS`.
- Never log or commit bot tokens, signed initData, real phone numbers or production order exports.

## 7. First-version limitations

ShopBot submits an order request and notifies the seller. It does not collect card data or process payments. Payment, delivery and final order confirmation are handled manually by the seller.

# ShopBot Mini App Implementation Plan

> **For agentic workers:** Execute this plan task-by-task. Use test-driven development for every behavior change. Work on the `shopbot-miniapp` branch in `w1zxt/telegram-order-bot`; do not commit directly to `main`.

**Goal:** Turn the existing aiogram/SQLite storefront into a Telegram Mini App with a React storefront, FastAPI API, server-verified Telegram identity, customer cart and order history, while preserving the existing Telegram bot/admin workflow.

**Architecture:** Keep the existing Python package and SQLite database as the source of truth. Add a FastAPI layer that verifies Telegram Web App `initData` on every customer API request and uses the verified Telegram user ID for all data access. Add a React/Vite/TypeScript frontend that talks only to that API; keep aiogram as the bot entry point and administrator notification channel.

**Tech Stack:** Python 3.11+; aiogram 3; FastAPI; Uvicorn; SQLite; pytest + httpx; React; Vite; TypeScript; Vitest; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-08-six-telegram-projects-design.md`

## Global Constraints

- Use the user-approved stack: React + Vite + TypeScript + FastAPI + aiogram.
- Preserve the existing repository URL and current bot workflows; make surgical, backwards-compatible changes.
- SQLite remains the first-version database; do not introduce PostgreSQL, Redis, Docker, ORM, or payment integration without a new requirement.
- Orders are manual-confirmation requests; do not add card collection or payment processing.
- Do not commit bot tokens, production databases, real customer data, or other secrets.
- Trust only server-verified Telegram `initData`; never trust `initDataUnsafe` as authentication.
- Derive the customer ID from verified Telegram data, never from a request-body user ID.
- Enforce customer ownership in every cart/order endpoint and admin authorization on the server.
- Preserve the existing bot-only workflow when `WEBAPP_URL` is not configured.
- Add tests before production code and observe each new test fail for the intended reason.
- Keep changes small, avoid speculative abstractions, and follow existing project conventions where practical.

## Review Focus

- Forged, expired, future-dated, malformed, or duplicate Telegram initData fields must be rejected.
- One Telegram user must never read or mutate another user's cart or orders.
- A product becoming inactive or changing price must not corrupt an already-created order's item snapshot.
- Repeated checkout requests must not create accidental duplicate orders from a cleared cart.
- API errors and Telegram API failures must not leak secrets or expose internal exception details.
- A browser opened outside Telegram must not be able to authenticate by supplying a claimed user ID.

---

### Task 1: Verify Telegram Mini App identity

**Files:**
- Create: `telegram_order_bot/auth.py`
- Create: `tests/test_auth.py`
- Modify: `pyproject.toml` only if a test dependency is required.

**Interfaces:**
- Produces: `verify_init_data(init_data: str, bot_token: str, *, now: int | None = None, max_age_seconds: int = 86400) -> TelegramUser`.
- Produces: `TelegramUser(id: int, username: str | None, first_name: str | None)`.
- Produces: `TelegramAuthError(ValueError)`.

- [ ] **Step 1: Write failing tests** for a valid signed payload, a modified payload, an expired auth_date, a future auth_date, missing hash/user, malformed user JSON, and duplicate query keys.
- [ ] **Step 2: Run** `pytest tests/test_auth.py -q`. Expected: pytest reports collection errors because `telegram_order_bot.auth` does not exist yet; this is the intended RED result.
- [ ] **Step 3: Implement** HMAC verification using Telegram's Web App algorithm, constant-time hash comparison, strict parsing, timestamp bounds, and typed user extraction. Reject duplicate keys rather than silently choosing one.
- [ ] **Step 4: Run** `pytest tests/test_auth.py -q`. Expected: all auth tests pass.
- [ ] **Step 5: Commit** `feat(auth): verify Telegram Mini App init data`.

### Task 2: Extend SQLite store without breaking existing data

**Files:**
- Modify: `telegram_order_bot/db.py`
- Create or modify: `tests/test_db.py`

**Interfaces:**
- Extend product rows with `category: str` and `image_url: str | None`.
- Add `list_categories() -> list[str]`.
- Extend `list_products(query: str | None = None, category: str | None = None) -> list[dict]`.
- Add `list_orders_for_user(user_id: int) -> list[dict]`; each order includes its saved item snapshots.
- Preserve `create_order(...)`, `get_cart(...)`, and existing admin methods used by the bot.

- [ ] **Step 1: Write failing tests** for migrating an old database with no category/image_url columns, filtering by category and search text, isolating order history by user ID, and preserving product name/price snapshots after a product edit or deactivation.
- [ ] **Step 2: Run** `pytest tests/test_db.py -q`. Expected: the new tests fail against the current schema/API.
- [ ] **Step 3: Implement** a small idempotent schema migration using SQLite table metadata; add only the two product columns. Add the query methods with parameterized SQL and keep the existing transaction behavior.
- [ ] **Step 4: Run** `pytest tests/test_db.py -q`. Expected: all database tests pass, including the pre-existing tests.
- [ ] **Step 5: Commit** `feat(db): add Mini App catalog and customer order queries`.

### Task 3: Add authenticated FastAPI customer API

**Files:**
- Create: `telegram_order_bot/api.py`
- Create: `telegram_order_bot/api_schemas.py`
- Create: `telegram_order_bot/notifier.py`
- Create: `telegram_order_bot/api_main.py`
- Create: `tests/test_api.py`
- Modify: `pyproject.toml`

**Interfaces:**
- `create_app(settings: Settings, db: StoreDB, notifier: OrderNotifier | None = None) -> FastAPI`.
- Auth dependency reads `X-Telegram-Init-Data`, calls `verify_init_data`, and returns `TelegramUser`.
- Customer endpoints: `GET /api/health`, `GET /api/me`, `GET /api/products?q=&category=`, `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{product_id}`, `DELETE /api/cart`, `POST /api/orders`, `GET /api/orders`.
- `OrderNotifier.notify(order: dict) -> Awaitable[None]`; notification failure must not undo an already committed order.
- Use Pydantic request models for product IDs, quantity deltas, customer name, phone, and note.

- [ ] **Step 1: Write failing API tests** for unauthenticated access, invalid initData, current-user profile, catalog search/category, per-user cart isolation, quantity changes, empty-cart checkout rejection, successful order creation, order history isolation, and notification failure after commit.
- [ ] **Step 2: Run** `pytest tests/test_api.py -q`. Expected: pytest reports collection errors because `telegram_order_bot.api` does not exist yet; this is the intended RED result.
- [ ] **Step 3: Implement** the app factory, typed request/response models, auth dependency, route handlers, and a minimal Telegram notifier. Derive all user IDs from verified initData. Do not expose admin CRUD endpoints in the Mini App.
- [ ] **Step 4: Run** `pytest tests/test_api.py -q`. Expected: all API tests pass.
- [ ] **Step 5: Commit** `feat(api): add authenticated Mini App storefront API`.

### Task 4: Connect the Telegram bot to the Mini App

**Files:**
- Modify: `telegram_order_bot/config.py`
- Modify: `telegram_order_bot/keyboards.py`
- Modify: `telegram_order_bot/handlers.py`
- Modify: `telegram_order_bot/main.py`
- Modify: `telegram_order_bot/api_main.py`
- Modify: `.env.example`
- Modify: `tests/` with focused config/keyboard tests.

**Interfaces:**
- Add optional `Settings.webapp_url: str | None`.
- `main_menu(webapp_url: str | None = None)` shows a Telegram Web App button when configured and retains the current catalog/cart fallback otherwise.
- Add console entry point `telegram-order-api = telegram_order_bot.api_main:main`.

- [ ] **Step 1: Write failing tests** for optional WEBAPP_URL parsing, a Web App button when configured, and the unchanged legacy menu when it is absent.
- [ ] **Step 2: Run** the focused tests. Expected: new tests fail because the setting/button is not present.
- [ ] **Step 3: Implement** optional configuration, WebAppInfo button, API runner and notifier lifecycle. Keep the existing `telegram-order-bot` command working.
- [ ] **Step 4: Run** focused tests and the existing bot test suite. Expected: all pass.
- [ ] **Step 5: Commit** `feat(bot): launch the Telegram Mini App`.

### Task 5: Build the React Mini App

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/package-lock.json`
- Create: `frontend/index.html`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/api.ts`
- Create: `frontend/src/types.ts`
- Create: `frontend/src/styles.css`
- Create: `frontend/src/lib/format.ts`
- Create: `frontend/src/lib/format.test.ts`
- Create: `frontend/.env.example`

**Interfaces:**
- Read `window.Telegram.WebApp.initData`; send it unchanged in `X-Telegram-Init-Data` for API requests.
- API client functions: `getMe()`, `getProducts(query, category)`, `getCart()`, `addToCart(productId)`, `changeCartQuantity(productId, delta)`, `clearCart()`, `createOrder(payload)`, `getOrders()`.
- Do not persist Telegram initData or user data in localStorage.
- Use Telegram theme/viewport APIs where available, with a readable local preview state that clearly explains that authenticated checkout requires opening the app in Telegram.

- [ ] **Step 1: Create only the minimal frontend test harness** (`package.json`, TypeScript/Vite/Vitest configuration and lockfile), then write failing tests for price formatting and cart totals. Do not create the React app or production UI yet.
- [ ] **Step 2: Run** `cd frontend && npm test -- --run`. Expected: Vitest starts and the new tests fail because the production utility module is not implemented.
- [ ] **Step 3: Implement** a responsive storefront with catalog, category filter, search, product cards, cart, checkout form, order history, loading/empty/error states, and a clear Telegram-only authentication boundary. Keep visual dependencies minimal; use CSS and small focused components.
- [ ] **Step 4: Run** `cd frontend && npm test -- --run && npm run build`. Expected: tests and production build pass.
- [ ] **Step 5: Commit** `feat(frontend): add Telegram Mini App storefront`.

### Task 6: CI, documentation, and end-to-end verification

**Files:**
- Modify: `.github/workflows/tests.yml`
- Modify: `README.md`
- Modify: `.env.example`
- Create: `docs/mini-app-setup.md`
- Modify: `.gitignore` if needed.

- [ ] **Step 1: Add `ruff>=0.9,<1` to the Python dev dependencies and add a CI workflow check** that installs Python dev dependencies, runs Ruff and pytest, installs Node dependencies with `npm ci`, runs frontend tests and builds the frontend.
- [ ] **Step 2: Update documentation** with separate bot/API/frontend startup commands, BotFather Mini App URL setup, HTTPS requirement, environment variables, test commands, manual-order limitation, and deployment notes. Document that payment integration is not included.
- [ ] **Step 3: Run** `pytest`, `ruff check .`, `cd frontend && npm ci && npm test -- --run && npm run build`. Expected: all commands exit 0.
- [ ] **Step 4: Inspect** the final diff and scan for committed tokens, real customer data, broken API ownership checks, and frontend exposure of secrets.
- [ ] **Step 5: Commit** `docs(ci): document and verify ShopBot Mini App`.

## Completion Contract

ShopBot is ready for review only when all six tasks are implemented, the existing bot workflow still works, Python and frontend tests pass, the frontend production build passes, the Telegram initData signature is verified server-side, per-user data isolation is tested, and README instructions are reproducible. Do not claim production deployment or real payment support.

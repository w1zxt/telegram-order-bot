from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, status

from .auth import TelegramAuthError, TelegramUser, verify_init_data
from .api_schemas import (
    AddCartItemRequest,
    ChangeCartQuantityRequest,
    CheckoutRequest,
    OrderResponse,
)
from .config import Settings
from .db import StoreDB
from .notifier import OrderNotifier

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings,
    db: StoreDB,
    notifier: OrderNotifier | None = None,
) -> FastAPI:
    app = FastAPI(title=f"{settings.store_name} API", version="1.0.0")

    def current_user(
        init_data: str | None = Header(default=None, alias="X-Telegram-Init-Data"),
    ) -> TelegramUser:
        if not init_data:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Для доступа откройте магазин внутри Telegram.",
            )
        try:
            return verify_init_data(init_data, settings.bot_token)
        except TelegramAuthError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Не удалось проверить данные Telegram. Перезапустите магазин из чата с ботом.",
            ) from exc

    def cart_snapshot(user_id: int) -> dict:
        items = db.get_cart(user_id)
        return {
            "items": items,
            "total_minor": sum(item["subtotal_minor"] for item in items),
        }

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/me")
    def me(user: TelegramUser = Depends(current_user)) -> dict:
        return {"id": user.id, "username": user.username, "first_name": user.first_name}

    @app.get("/api/products")
    def products(
        q: str | None = Query(default=None, max_length=100),
        category: str | None = Query(default=None, max_length=80),
        user: TelegramUser = Depends(current_user),
    ) -> list[dict]:
        return db.list_products(query=q, category=category)

    @app.get("/api/categories")
    def categories(user: TelegramUser = Depends(current_user)) -> list[str]:
        return db.list_categories()

    @app.get("/api/cart")
    def get_cart(user: TelegramUser = Depends(current_user)) -> dict:
        return cart_snapshot(user.id)

    @app.post("/api/cart/items")
    def add_cart_item(
        payload: AddCartItemRequest,
        user: TelegramUser = Depends(current_user),
    ) -> dict:
        try:
            db.add_to_cart(user.id, payload.product_id)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        return cart_snapshot(user.id)

    @app.patch("/api/cart/items/{product_id}")
    def change_cart_quantity(
        payload: ChangeCartQuantityRequest,
        product_id: int = Path(gt=0),
        user: TelegramUser = Depends(current_user),
    ) -> dict:
        if not any(item["id"] == product_id for item in db.get_cart(user.id)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Позиция не найдена в корзине.")
        db.adjust_cart(user.id, product_id, payload.delta)
        return cart_snapshot(user.id)

    @app.delete("/api/cart")
    def clear_cart(user: TelegramUser = Depends(current_user)) -> dict:
        db.clear_cart(user.id)
        return cart_snapshot(user.id)

    @app.post("/api/orders", status_code=status.HTTP_201_CREATED, response_model=OrderResponse)
    async def create_order(
        payload: CheckoutRequest,
        user: TelegramUser = Depends(current_user),
    ) -> dict:
        try:
            order = db.create_order(
                user_id=user.id,
                username=user.username or "",
                customer_name=payload.customer_name,
                phone=payload.phone,
                note=payload.note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

        if notifier is not None:
            try:
                await notifier.notify(order)
            except Exception:
                logger.exception("Order #%s was saved but its notification failed.", order["id"])

        return {
            "id": order["id"],
            "customer_name": order["customer_name"],
            "phone": order["phone"],
            "note": order["note"],
            "status": order["status"],
            "total_minor": order["total_minor"],
            "created_at": order["created_at"],
            "items": [
                {
                    "product_id": item["id"],
                    "product_name": item["name"],
                    "unit_price_minor": item["price_minor"],
                    "quantity": item["quantity"],
                }
                for item in order["items"]
            ],
        }

    @app.get("/api/orders", response_model=list[OrderResponse])
    def order_history(user: TelegramUser = Depends(current_user)) -> list[dict]:
        return db.list_orders_for_user(user.id)

    return app

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import httpx
import pytest

from telegram_order_bot.config import Settings
from telegram_order_bot.db import StoreDB


BOT_TOKEN = "123456:api-test-token"

class SyncASGIClient:
    def __init__(self, app):
        self.app = app

    def request(self, method: str, url: str, **kwargs):
        async def send():
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                return await client.request(method, url, **kwargs)

        return asyncio.run(send())

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs):
        return self.request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs):
        return self.request("DELETE", url, **kwargs)


def signed_init_data(user_id: int, username: str = "buyer") -> str:
    fields = {
        "auth_date": str(int(time.time())),
        "query_id": "AAEAAAE",
        "user": json.dumps(
            {"id": user_id, "first_name": "Buyer", "username": username},
            separators=(",", ":"),
        ),
    }
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    signature = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode([*fields.items(), ("hash", signature)])


def auth_headers(user_id: int) -> dict[str, str]:
    return {"X-Telegram-Init-Data": signed_init_data(user_id)}


def make_client(tmp_path, notifier=None):
    try:
        from telegram_order_bot.api import create_app
    except ModuleNotFoundError:
        pytest.fail("telegram_order_bot.api must provide the Mini App API")

    settings = Settings(
        bot_token=BOT_TOKEN,
        admin_ids=frozenset({999}),
        database_path=str(tmp_path / "store.sqlite3"),
        store_name="Test Store",
        currency="RUB",
    )
    db = StoreDB(settings.database_path)
    product_id = db.add_product(
        "Blue mug",
        1200,
        "Ceramic cup",
        category="Home",
        image_url="https://example.com/mug.png",
    )
    db.add_product("Red shirt", 2500, "Cotton clothing", category="Clothing")
    return SyncASGIClient(create_app(settings, db, notifier=notifier)), db, product_id


def test_customer_api_requires_telegram_authentication(tmp_path):
    client, _, _ = make_client(tmp_path)

    response = client.get("/api/products")

    assert response.status_code == 401, response.text


def test_customer_api_rejects_tampered_init_data(tmp_path):
    client, _, _ = make_client(tmp_path)
    invalid = signed_init_data(123).replace("buyer", "attacker")

    response = client.get("/api/me", headers={"X-Telegram-Init-Data": invalid})

    assert response.status_code == 401


def test_me_uses_verified_telegram_user(tmp_path):
    client, _, _ = make_client(tmp_path)

    response = client.get("/api/me", headers=auth_headers(123))

    assert response.status_code == 200
    assert response.json() == {"id": 123, "username": "buyer", "first_name": "Buyer"}


def test_catalog_supports_search_and_category_filters(tmp_path):
    client, _, _ = make_client(tmp_path)
    headers = auth_headers(123)

    response = client.get("/api/products?q=blue&category=Home", headers=headers)

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == ["Blue mug"]
    assert response.json()[0]["image_url"] == "https://example.com/mug.png"


def test_cart_is_isolated_between_telegram_users(tmp_path):
    client, _, product_id = make_client(tmp_path)

    added = client.post(
        "/api/cart/items",
        json={"product_id": product_id},
        headers=auth_headers(101),
    )
    first_user_cart = client.get("/api/cart", headers=auth_headers(101))
    second_user_cart = client.get("/api/cart", headers=auth_headers(202))

    assert added.status_code == 200
    assert first_user_cart.json()["items"][0]["quantity"] == 1
    assert second_user_cart.json() == {"items": [], "total_minor": 0}


def test_cart_quantity_can_be_changed(tmp_path):
    client, _, product_id = make_client(tmp_path)
    headers = auth_headers(123)
    client.post("/api/cart/items", json={"product_id": product_id}, headers=headers)
    client.post("/api/cart/items", json={"product_id": product_id}, headers=headers)

    response = client.patch(
        f"/api/cart/items/{product_id}",
        json={"delta": -1},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 1
    assert response.json()["total_minor"] == 1200


def test_checkout_rejects_an_empty_cart(tmp_path):
    client, _, _ = make_client(tmp_path)

    response = client.post(
        "/api/orders",
        json={"customer_name": "Buyer", "phone": "+100000000", "note": ""},
        headers=auth_headers(123),
    )

    assert response.status_code == 409


def test_order_creation_and_history_are_private(tmp_path):
    client, _, product_id = make_client(tmp_path)
    client.post("/api/cart/items", json={"product_id": product_id}, headers=auth_headers(101))

    created = client.post(
        "/api/orders",
        json={"customer_name": "Buyer", "phone": "+100000000", "note": "Leave at desk"},
        headers=auth_headers(101),
    )
    own_history = client.get("/api/orders", headers=auth_headers(101))
    other_history = client.get("/api/orders", headers=auth_headers(202))

    assert created.status_code == 201
    created_order = created.json()
    assert created_order["total_minor"] == 1200
    assert created_order["created_at"]
    assert created_order["items"] == [
        {
            "product_id": product_id,
            "product_name": "Blue mug",
            "unit_price_minor": 1200,
            "quantity": 1,
        }
    ]
    assert "user_id" not in created_order
    assert own_history.json()[0]["id"] == created_order["id"]
    assert "user_id" not in own_history.json()[0]
    assert "username" not in own_history.json()[0]
    assert own_history.json()[0]["items"][0]["product_name"] == "Blue mug"
    assert other_history.json() == []


def test_notification_failure_does_not_undo_committed_order(tmp_path):
    class FailingNotifier:
        async def notify(self, order):
            raise RuntimeError("Telegram is temporarily unavailable.")

    client, db, product_id = make_client(tmp_path, notifier=FailingNotifier())
    headers = auth_headers(123)
    client.post("/api/cart/items", json={"product_id": product_id}, headers=headers)

    response = client.post(
        "/api/orders",
        json={"customer_name": "Buyer", "phone": "+100000000", "note": ""},
        headers=headers,
    )

    assert response.status_code == 201
    assert len(db.list_orders_for_user(123)) == 1



@pytest.mark.parametrize("phone", ["abcde", "12345abc", "+++++"])
def test_checkout_rejects_invalid_phone_numbers_without_clearing_cart(tmp_path, phone):
    client, db, product_id = make_client(tmp_path)
    headers = auth_headers(123)
    client.post("/api/cart/items", json={"product_id": product_id}, headers=headers)

    response = client.post(
        "/api/orders",
        json={"customer_name": "Buyer", "phone": phone, "note": ""},
        headers=headers,
    )

    assert response.status_code == 422
    assert db.get_cart(123)[0]["id"] == product_id
    assert db.list_orders_for_user(123) == []

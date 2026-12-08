from telegram_order_bot.db import StoreDB


def test_cart_checkout_and_order_status(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    product_id = db.add_product("Test item", 1250, "A test product")
    db.add_to_cart(42, product_id)
    db.add_to_cart(42, product_id)

    cart = db.get_cart(42)
    assert len(cart) == 1
    assert cart[0]["quantity"] == 2
    assert cart[0]["subtotal_minor"] == 2500

    order = db.create_order(42, "tester", "Alex", "+100000000", "Leave at desk")
    assert order["total_minor"] == 2500
    assert order["items"][0]["quantity"] == 2
    assert db.get_cart(42) == []

    updated = db.update_order_status(order["id"], "accepted")
    assert updated["status"] == "accepted"
    assert db.list_orders()[0]["id"] == order["id"]


def test_seed_products_only_runs_once(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    db.seed_products()
    first_count = len(db.list_products())
    db.seed_products()
    assert len(db.list_products()) == first_count
    assert first_count == 3


def test_cart_quantity_decrements_and_removes(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    product_id = db.add_product("One", 100, "")
    db.add_to_cart(7, product_id)
    db.add_to_cart(7, product_id)
    db.adjust_cart(7, product_id, -1)
    assert db.get_cart(7)[0]["quantity"] == 1
    db.adjust_cart(7, product_id, -1)
    assert db.get_cart(7) == []

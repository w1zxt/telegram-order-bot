from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier, BrokenBarrierError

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
    assert first_count == 6


def test_cart_quantity_decrements_and_removes(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    product_id = db.add_product("One", 100, "")
    db.add_to_cart(7, product_id)
    db.add_to_cart(7, product_id)
    db.adjust_cart(7, product_id, -1)
    assert db.get_cart(7)[0]["quantity"] == 1
    db.adjust_cart(7, product_id, -1)
    assert db.get_cart(7) == []


def test_old_database_migrates_catalog_columns_without_losing_products(tmp_path):
    import sqlite3

    path = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            price_minor INTEGER NOT NULL CHECK(price_minor > 0),
            active INTEGER NOT NULL DEFAULT 1
        );
        INSERT INTO products(name, description, price_minor)
        VALUES ('Legacy item', 'Keep this row', 2500);
        """
    )
    connection.commit()
    connection.close()

    db = StoreDB(path)
    product = db.get_product(1)

    assert product["name"] == "Legacy item"
    assert product["price_minor"] == 2500
    assert product["category"] == ""
    assert product["image_url"] is None


def test_catalog_supports_category_and_text_filters(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    db.add_product("Blue mug", 1200, "Ceramic cup", category="Home", image_url="https://example.com/mug.png")
    db.add_product("Red shirt", 2500, "Cotton clothing", category="Clothing")
    db.add_product("Blue plate", 1800, "Ceramic tableware", category="Home")

    assert [item["name"] for item in db.list_products(category="Home")] == ["Blue mug", "Blue plate"]
    assert [item["name"] for item in db.list_products(query="cotton")] == ["Red shirt"]
    assert [item["name"] for item in db.list_products(query="blue", category="Home")] == ["Blue mug", "Blue plate"]
    assert db.list_categories() == ["Clothing", "Home"]
    assert db.get_product(1)["image_url"] == "https://example.com/mug.png"


def test_customer_order_history_is_private_and_keeps_item_snapshots(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    product_id = db.add_product("Original name", 1500, "Original description")
    db.add_to_cart(101, product_id)
    order = db.create_order(101, "buyer", "Buyer", "+100000000", "Deliver carefully")

    with db._connection() as connection:
        connection.execute(
            "UPDATE products SET name = ?, price_minor = ?, active = 0 WHERE id = ?",
            ("Changed name", 9900, product_id),
        )

    history = db.list_orders_for_user(101)
    assert len(history) == 1
    assert history[0]["id"] == order["id"]
    assert history[0]["items"] == [
        {
            "product_id": product_id,
            "product_name": "Original name",
            "unit_price_minor": 1500,
            "quantity": 1,
        }
    ]
    assert db.list_orders_for_user(202) == []



def test_concurrent_checkout_creates_only_one_order_from_a_cart(tmp_path):
    db = StoreDB(tmp_path / "concurrent.sqlite3")
    product_id = db.add_product("Limited item", 2500, "One item")
    db.add_to_cart(42, product_id)
    barrier = Barrier(2)
    original_connection = db._connection

    class CoordinatedConnection:
        def __init__(self, connection):
            self.connection = connection

        def execute(self, sql, parameters=()):
            cursor = self.connection.execute(sql, parameters)
            if sql.lstrip().startswith(
                "SELECT p.id, p.name, p.price_minor, c.quantity"
            ):
                try:
                    barrier.wait(timeout=0.5)
                except BrokenBarrierError:
                    pass
            return cursor

        def executemany(self, sql, parameters):
            return self.connection.executemany(sql, parameters)

    @contextmanager
    def coordinated_connection():
        with original_connection() as connection:
            yield CoordinatedConnection(connection)

    db._connection = coordinated_connection

    def checkout():
        try:
            db.create_order(42, "buyer", "Buyer", "+100000000")
            return "created"
        except ValueError as exc:
            assert str(exc) == "Корзина пуста."
            return "empty"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: checkout(), range(2)))

    assert sorted(results) == ["created", "empty"]
    assert len(db.list_orders_for_user(42)) == 1
    assert db.get_cart(42) == []



def test_seed_catalog_matches_the_mini_app_demo_store(tmp_path):
    db = StoreDB(tmp_path / "store.sqlite3")
    db.seed_products()

    products = db.list_products()

    assert [(item["name"], item["price_minor"], item["category"]) for item in products] == [
        ("Кофейный набор", 129000, "Наборы"),
        ("Термокружка", 89000, "Аксессуары"),
        ("Ежедневник", 65000, "Канцелярия"),
        ("Холщовая сумка", 79000, "Аксессуары"),
        ("Свеча «Тихий вечер»", 54000, "Для дома"),
        ("Набор открыток", 32000, "Канцелярия"),
    ]

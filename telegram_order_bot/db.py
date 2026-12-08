from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class StoreDB:
    def __init__(self, database_path: str | Path):
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS products (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    price_minor INTEGER NOT NULL CHECK(price_minor > 0),
                    active INTEGER NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS cart_items (
                    user_id INTEGER NOT NULL,
                    product_id INTEGER NOT NULL REFERENCES products(id),
                    quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 99),
                    PRIMARY KEY (user_id, product_id)
                );
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT NOT NULL DEFAULT '',
                    customer_name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'pending',
                    total_minor INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                    product_id INTEGER,
                    product_name TEXT NOT NULL,
                    unit_price_minor INTEGER NOT NULL,
                    quantity INTEGER NOT NULL
                );
                """
            )

    def seed_products(self) -> None:
        with self._connection() as connection:
            count = connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            if count:
                return
            connection.executemany(
                "INSERT INTO products(name, description, price_minor) VALUES (?, ?, ?)",
                [
                    ("Starter pack", "A sample item. Replace it with your own product.", 49900),
                    ("Premium pack", "A second sample item for testing the cart.", 99900),
                    ("Consultation", "A sample service with manual order confirmation.", 150000),
                ],
            )

    def list_products(self) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, name, description, price_minor FROM products WHERE active = 1 ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_product(self, product_id: int) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, name, description, price_minor FROM products WHERE id = ? AND active = 1",
                (product_id,),
            ).fetchone()
            return dict(row) if row else None

    def add_product(self, name: str, price_minor: int, description: str = "") -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Product name cannot be empty.")
        if price_minor <= 0:
            raise ValueError("Product price must be greater than zero.")
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT INTO products(name, description, price_minor) VALUES (?, ?, ?)",
                (clean_name, description.strip(), price_minor),
            )
            return int(cursor.lastrowid)

    def add_to_cart(self, user_id: int, product_id: int) -> None:
        product = self.get_product(product_id)
        if not product:
            raise ValueError("This product is no longer available.")
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO cart_items(user_id, product_id, quantity) VALUES (?, ?, 1)
                ON CONFLICT(user_id, product_id)
                DO UPDATE SET quantity = MIN(cart_items.quantity + 1, 99)
                """,
                (user_id, product_id),
            )

    def adjust_cart(self, user_id: int, product_id: int, delta: int) -> None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
                (user_id, product_id),
            ).fetchone()
            if not row:
                return
            quantity = row["quantity"] + delta
            if quantity <= 0:
                connection.execute(
                    "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
                    (user_id, product_id),
                )
            else:
                connection.execute(
                    "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
                    (min(quantity, 99), user_id, product_id),
                )

    def get_cart(self, user_id: int) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT p.id, p.name, p.price_minor, c.quantity,
                       p.price_minor * c.quantity AS subtotal_minor
                FROM cart_items c
                JOIN products p ON p.id = c.product_id
                WHERE c.user_id = ? AND p.active = 1
                ORDER BY p.id
                """,
                (user_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def clear_cart(self, user_id: int) -> None:
        with self._connection() as connection:
            connection.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))

    def create_order(
        self,
        user_id: int,
        username: str,
        customer_name: str,
        phone: str,
        note: str = "",
    ) -> dict[str, Any]:
        with self._connection() as connection:
            items = connection.execute(
                """
                SELECT p.id, p.name, p.price_minor, c.quantity
                FROM cart_items c
                JOIN products p ON p.id = c.product_id
                WHERE c.user_id = ? AND p.active = 1
                ORDER BY p.id
                """,
                (user_id,),
            ).fetchall()
            if not items:
                raise ValueError("Your cart is empty.")
            total = sum(item["price_minor"] * item["quantity"] for item in items)
            cursor = connection.execute(
                """
                INSERT INTO orders(user_id, username, customer_name, phone, note, total_minor)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, username, customer_name.strip(), phone.strip(), note.strip(), total),
            )
            order_id = int(cursor.lastrowid)
            connection.executemany(
                """
                INSERT INTO order_items(order_id, product_id, product_name, unit_price_minor, quantity)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (order_id, item["id"], item["name"], item["price_minor"], item["quantity"])
                    for item in items
                ],
            )
            connection.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
            return {
                "id": order_id,
                "user_id": user_id,
                "customer_name": customer_name.strip(),
                "phone": phone.strip(),
                "note": note.strip(),
                "total_minor": total,
                "items": [dict(item) for item in items],
                "status": "pending",
            }

    def list_orders(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT id, user_id, customer_name, phone, total_minor, status, created_at
                FROM orders ORDER BY id DESC LIMIT ?
                """,
                (max(1, min(limit, 50)),),
            ).fetchall()
            return [dict(row) for row in rows]

    def update_order_status(self, order_id: int, status: str) -> dict[str, Any] | None:
        allowed = {"pending", "accepted", "completed", "cancelled"}
        if status not in allowed:
            raise ValueError(f"Status must be one of: {', '.join(sorted(allowed))}.")
        with self._connection() as connection:
            connection.execute(
                "UPDATE orders SET status = ? WHERE id = ?",
                (status, order_id),
            )
            row = connection.execute(
                "SELECT id, user_id, status FROM orders WHERE id = ?",
                (order_id,),
            ).fetchone()
            return dict(row) if row else None

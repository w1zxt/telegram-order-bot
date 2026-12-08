from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from collections.abc import Iterator
from typing import Any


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
                    active INTEGER NOT NULL DEFAULT 1,
                    category TEXT NOT NULL DEFAULT '',
                    image_url TEXT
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
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(products)").fetchall()
            }
            if "category" not in columns:
                connection.execute("ALTER TABLE products ADD COLUMN category TEXT NOT NULL DEFAULT ''")
            if "image_url" not in columns:
                connection.execute("ALTER TABLE products ADD COLUMN image_url TEXT")

    def seed_products(self) -> None:
        with self._connection() as connection:
            count = connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]
            if count:
                return
            connection.executemany(
                "INSERT INTO products(name, description, price_minor, category) VALUES (?, ?, ?, ?)",
                [
                    (
                        "Кофейный набор",
                        "Всё для спокойного утра: чашка, дрип-пакеты и открытка",
                        129000,
                        "Наборы",
                    ),
                    (
                        "Термокружка",
                        "Держит тепло и помещается в сумку на каждый день",
                        89000,
                        "Аксессуары",
                    ),
                    (
                        "Ежедневник",
                        "Недатированные страницы для планов и заметок",
                        65000,
                        "Канцелярия",
                    ),
                    (
                        "Холщовая сумка",
                        "Плотный хлопок, длинные ручки и простой силуэт",
                        79000,
                        "Аксессуары",
                    ),
                    (
                        "Свеча «Тихий вечер»",
                        "Мягкий аромат дерева и ванили",
                        54000,
                        "Для дома",
                    ),
                    (
                        "Набор открыток",
                        "Шесть минималистичных открыток для близких",
                        32000,
                        "Канцелярия",
                    ),
                ],
            )

    def list_products(
        self,
        query: str | None = None,
        category: str | None = None,
    ) -> list[dict[str, Any]]:
        conditions = ["active = 1"]
        parameters: list[Any] = []
        if query and query.strip():
            pattern = f"%{query.strip()}%"
            conditions.append("(name LIKE ? COLLATE NOCASE OR description LIKE ? COLLATE NOCASE)")
            parameters.extend([pattern, pattern])
        if category and category.strip():
            conditions.append("category = ?")
            parameters.append(category.strip())

        with self._connection() as connection:
            rows = connection.execute(
                "SELECT id, name, description, price_minor, category, image_url "
                f"FROM products WHERE {' AND '.join(conditions)} ORDER BY id",
                parameters,
            ).fetchall()
            return [dict(row) for row in rows]

    def list_categories(self) -> list[str]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT category FROM products "
                "WHERE active = 1 AND category != '' ORDER BY category COLLATE NOCASE"
            ).fetchall()
            return [row["category"] for row in rows]

    def get_product(self, product_id: int) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT id, name, description, price_minor, category, image_url "
                "FROM products WHERE id = ? AND active = 1",
                (product_id,),
            ).fetchone()
            return dict(row) if row else None

    def add_product(
        self,
        name: str,
        price_minor: int,
        description: str = "",
        *,
        category: str = "",
        image_url: str | None = None,
    ) -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Укажите название товара.")
        if price_minor <= 0:
            raise ValueError("Цена должна быть больше нуля.")
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT INTO products(name, description, price_minor, category, image_url) "
                "VALUES (?, ?, ?, ?, ?)",
                (clean_name, description.strip(), price_minor, category.strip(), image_url.strip() if image_url else None),
            )
            return int(cursor.lastrowid)

    def add_to_cart(self, user_id: int, product_id: int) -> None:
        product = self.get_product(product_id)
        if not product:
            raise ValueError("Этот товар больше недоступен.")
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
            connection.execute("BEGIN IMMEDIATE")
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
                raise ValueError("Корзина пуста.")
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
            created_at = connection.execute(
                "SELECT created_at FROM orders WHERE id = ?",
                (order_id,),
            ).fetchone()["created_at"]
            return {
                "id": order_id,
                "user_id": user_id,
                "customer_name": customer_name.strip(),
                "phone": phone.strip(),
                "note": note.strip(),
                "total_minor": total,
                "created_at": created_at,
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

    def list_orders_for_user(self, user_id: int) -> list[dict[str, Any]]:
        with self._connection() as connection:
            orders = connection.execute(
                """
                SELECT id, user_id, username, customer_name, phone, note,
                       status, total_minor, created_at
                FROM orders
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (user_id,),
            ).fetchall()
            result = []
            for order in orders:
                item_rows = connection.execute(
                    """
                    SELECT product_id, product_name, unit_price_minor, quantity
                    FROM order_items
                    WHERE order_id = ?
                    ORDER BY id
                    """,
                    (order["id"],),
                ).fetchall()
                item = dict(order)
                item["items"] = [dict(row) for row in item_rows]
                result.append(item)
            return result

    def update_order_status(self, order_id: int, status: str) -> dict[str, Any] | None:
        allowed = {"pending", "accepted", "completed", "cancelled"}
        if status not in allowed:
            raise ValueError(f"Допустимые статусы: {', '.join(sorted(allowed))}.")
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

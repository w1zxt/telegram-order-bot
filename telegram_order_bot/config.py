from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    admin_ids: frozenset[int]
    database_path: str
    store_name: str
    currency: str

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token or token == "PASTE_TOKEN_FROM_BOTFATHER_HERE":
            raise ValueError("Set BOT_TOKEN in your .env file (create a bot with @BotFather).")

        raw_admins = os.getenv("ADMIN_IDS", "").strip()
        admin_ids: set[int] = set()
        for value in raw_admins.split(","):
            value = value.strip()
            if value:
                try:
                    admin_ids.add(int(value))
                except ValueError as exc:
                    raise ValueError(f"ADMIN_IDS must contain numeric Telegram IDs: {value!r}") from exc
        if not admin_ids:
            raise ValueError("Set at least one numeric Telegram user ID in ADMIN_IDS.")

        return cls(
            bot_token=token,
            admin_ids=frozenset(admin_ids),
            database_path=os.getenv("DATABASE_PATH", "data/orders.sqlite3").strip(),
            store_name=os.getenv("STORE_NAME", "My Store").strip() or "My Store",
            currency=os.getenv("CURRENCY", "RUB").strip().upper() or "RUB",
        )

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class Settings:
    bot_token: str
    admin_ids: frozenset[int]
    database_path: str
    store_name: str
    currency: str
    webapp_url: str | None = None

    @classmethod
    def from_env(cls) -> Settings:
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token or token == "PASTE_TOKEN_FROM_BOTFATHER_HERE":
            raise ValueError("Set BOT_TOKEN in your .env file (create a bot with @BotFather).")

        raw_admins = os.getenv("ADMIN_IDS", "").strip()
        admin_ids: set[int] = set()
        for value in raw_admins.split(","):
            value = value.strip()
            if value:
                try:
                    admin_id = int(value)
                except ValueError as exc:
                    raise ValueError(f"ADMIN_IDS must contain numeric Telegram IDs: {value!r}") from exc
                if admin_id <= 0:
                    raise ValueError("ADMIN_IDS must contain positive Telegram user IDs.")
                admin_ids.add(admin_id)
        if not admin_ids:
            raise ValueError("Set at least one numeric Telegram user ID in ADMIN_IDS.")

        webapp_url = os.getenv("WEBAPP_URL", "").strip() or None
        if webapp_url:
            try:
                parsed_url = urlsplit(webapp_url)
                _ = parsed_url.port
            except ValueError as exc:
                raise ValueError(
                    "WEBAPP_URL must be an absolute HTTPS URL without embedded credentials."
                ) from exc
            if (
                parsed_url.scheme != "https"
                or not parsed_url.hostname
                or parsed_url.username is not None
                or parsed_url.password is not None
                or any(character.isspace() for character in webapp_url)
            ):
                raise ValueError(
                    "WEBAPP_URL must be an absolute HTTPS URL without embedded credentials."
                )

        return cls(
            bot_token=token,
            admin_ids=frozenset(admin_ids),
            database_path=os.getenv("DATABASE_PATH", "").strip() or "data/orders.sqlite3",
            store_name=os.getenv("STORE_NAME", "My Store").strip() or "My Store",
            currency=os.getenv("CURRENCY", "RUB").strip().upper() or "RUB",
            webapp_url=webapp_url,
        )

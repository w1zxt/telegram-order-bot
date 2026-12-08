from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl


class TelegramAuthError(ValueError):
    """Raised when Telegram Mini App initData cannot be trusted."""


@dataclass(frozen=True, slots=True)
class TelegramUser:
    id: int
    username: str | None = None
    first_name: str | None = None


def verify_init_data(
    init_data: str,
    bot_token: str,
    *,
    now: int | None = None,
    max_age_seconds: int = 86_400,
) -> TelegramUser:
    """Verify Telegram Web App initData and return its authenticated user."""
    if not init_data or not bot_token:
        raise TelegramAuthError("Missing Telegram initData or bot token.")
    if max_age_seconds < 0:
        raise TelegramAuthError("max_age_seconds cannot be negative.")

    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise TelegramAuthError("Malformed Telegram initData.") from exc

    fields: dict[str, str] = {}
    for key, value in pairs:
        if not key or key in fields:
            raise TelegramAuthError("Duplicate or empty initData field.")
        fields[key] = value

    received_hash = fields.pop("hash", "")
    if len(received_hash) != 64:
        raise TelegramAuthError("Missing or invalid initData hash.")
    try:
        bytes.fromhex(received_hash)
    except ValueError as exc:
        raise TelegramAuthError("Invalid initData hash.") from exc

    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key,
        data_check_string.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise TelegramAuthError("Telegram initData signature is invalid.")

    try:
        auth_date = int(fields["auth_date"])
    except (KeyError, ValueError) as exc:
        raise TelegramAuthError("Missing or invalid auth_date.") from exc

    current_time = int(time.time()) if now is None else int(now)
    if auth_date > current_time + 30:
        raise TelegramAuthError("Telegram initData was issued in the future.")
    if current_time - auth_date > max_age_seconds:
        raise TelegramAuthError("Telegram initData has expired.")

    try:
        user_data = json.loads(fields["user"])
    except (KeyError, json.JSONDecodeError) as exc:
        raise TelegramAuthError("Missing or invalid Telegram user data.") from exc

    if not isinstance(user_data, dict):
        raise TelegramAuthError("Invalid Telegram user data.")
    user_id = user_data.get("id")
    if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
        raise TelegramAuthError("Telegram user ID is missing or invalid.")

    username = user_data.get("username")
    first_name = user_data.get("first_name")
    if username is not None and not isinstance(username, str):
        raise TelegramAuthError("Invalid Telegram username.")
    if first_name is not None and not isinstance(first_name, str):
        raise TelegramAuthError("Invalid Telegram first name.")

    return TelegramUser(id=user_id, username=username, first_name=first_name)

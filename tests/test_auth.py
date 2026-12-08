from __future__ import annotations

import hashlib
import hmac
import importlib
import json
from urllib.parse import urlencode

import pytest


BOT_TOKEN = "123456:unit-test-token"
NOW = 1_700_000_000


def signed_init_data(**overrides: str) -> str:
    fields = {
        "auth_date": str(NOW),
        "query_id": "AAEAAAE",
        "user": json.dumps(
            {"id": 12345, "first_name": "Test", "username": "tester"},
            separators=(",", ":"),
        ),
    }
    fields.update(overrides)
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
    signature = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode([*fields.items(), ("hash", signature)])


def auth_module():
    try:
        return importlib.import_module("telegram_order_bot.auth")
    except ModuleNotFoundError:
        pytest.fail("telegram_order_bot.auth must implement Telegram Mini App initData verification")


def test_verify_accepts_valid_signed_init_data():
    auth = auth_module()

    user = auth.verify_init_data(signed_init_data(), BOT_TOKEN, now=NOW)

    assert user.id == 12345
    assert user.username == "tester"
    assert user.first_name == "Test"


def test_verify_rejects_tampered_payload():
    auth = auth_module()
    payload = signed_init_data().replace("tester", "attacker")

    with pytest.raises(auth.TelegramAuthError):
        auth.verify_init_data(payload, BOT_TOKEN, now=NOW)


def test_verify_rejects_expired_auth_date():
    auth = auth_module()
    payload = signed_init_data(auth_date=str(NOW - 86_401))

    with pytest.raises(auth.TelegramAuthError):
        auth.verify_init_data(payload, BOT_TOKEN, now=NOW)


def test_verify_rejects_future_auth_date():
    auth = auth_module()
    payload = signed_init_data(auth_date=str(NOW + 31))

    with pytest.raises(auth.TelegramAuthError):
        auth.verify_init_data(payload, BOT_TOKEN, now=NOW)


@pytest.mark.parametrize(
    "payload",
    [
        "auth_date=1700000000&user=%7B%22id%22%3A12345%7D",
        "auth_date=1700000000&hash=not-a-hash",
        "hash=not-a-hash&user=%7B%22id%22%3A12345%7D",
    ],
)
def test_verify_rejects_missing_hash_or_user(payload: str):
    auth = auth_module()

    with pytest.raises(auth.TelegramAuthError):
        auth.verify_init_data(payload, BOT_TOKEN, now=NOW)


def test_verify_rejects_malformed_user_json():
    auth = auth_module()
    payload = signed_init_data(user="{not-json")

    with pytest.raises(auth.TelegramAuthError):
        auth.verify_init_data(payload, BOT_TOKEN, now=NOW)


def test_verify_rejects_duplicate_query_keys():
    auth = auth_module()
    valid = signed_init_data()
    payload = f"{valid}&auth_date={NOW}"

    with pytest.raises(auth.TelegramAuthError):
        auth.verify_init_data(payload, BOT_TOKEN, now=NOW)



def test_verify_matches_a_fixed_telegram_hmac_vector():
    auth = auth_module()
    bot_token = "test-token-for-shopbot-miniapp"
    init_data = (
        "query_id=AAHdF6IQAAAAAN0XohDhrOrc"
        "&user=%7B%22id%22%3A279058397%2C%22first_name%22%3A%22Vladislav%22"
        "%2C%22last_name%22%3A%22Kibenko%22%2C%22username%22%3A%22vdkfrost%22"
        "%2C%22language_code%22%3A%22ru%22%2C%22is_premium%22%3Atrue%7D"
        "&auth_date=1662771648"
        "&hash=be4892ca091fca45916a7993815dcfe3a56307bd1ad8874a90a560b7e9b6ac66"
    )

    user = auth.verify_init_data(init_data, bot_token, now=1662771648)

    assert user.id == 279058397
    assert user.first_name == "Vladislav"
    assert user.username == "vdkfrost"

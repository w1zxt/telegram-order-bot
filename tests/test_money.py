import pytest

from telegram_order_bot.money import format_price, parse_price_minor


def test_parse_price_uses_minor_units():
    assert parse_price_minor("199.90") == 19990
    assert parse_price_minor("12,5") == 1250


def test_parse_price_rejects_zero_and_invalid():
    with pytest.raises(ValueError):
        parse_price_minor("0")
    with pytest.raises(ValueError):
        parse_price_minor("abc")


def test_format_price():
    assert format_price(19990, "RUB") == "199.90 RUB"

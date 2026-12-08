from __future__ import annotations

import importlib

import pytest


def parser_module():
    try:
        return importlib.import_module("telegram_order_bot.product_commands")
    except ModuleNotFoundError:
        pytest.fail("product_commands must parse optional catalog category and image fields")


def test_legacy_add_product_command_remains_supported():
    parser = parser_module()

    assert parser.parse_add_product_command("Coffee | 12.50 | Espresso") == (
        "Coffee",
        1250,
        "Espresso",
        "",
        None,
    )


def test_add_product_command_accepts_category_and_image_url():
    parser = parser_module()

    assert parser.parse_add_product_command(
        "Coffee | 12.50 | Espresso | Drinks | https://example.com/coffee.jpg"
    ) == (
        "Coffee",
        1250,
        "Espresso",
        "Drinks",
        "https://example.com/coffee.jpg",
    )


@pytest.mark.parametrize(
    "raw",
    [
        "Coffee | 12.50",
        "Coffee | 12.50 | Espresso | Drinks | http://example.com/coffee.jpg",
        "Coffee | 12.50 | Espresso | Drinks | file:///etc/passwd",
        "Coffee | 12.50 | Espresso | Drinks | javascript:alert(1)",
    ],
)
def test_add_product_command_rejects_invalid_input(raw):
    parser = parser_module()

    with pytest.raises(ValueError):
        parser.parse_add_product_command(raw)

import pytest

from telegram_order_bot.validation import normalize_phone_number


@pytest.mark.parametrize(
    "phone",
    [
        "+7 (999) 123-45-67",
        "0049 30 1234567",
        "123 456 7890",
    ],
)
def test_normalize_phone_number_accepts_international_formats(phone):
    assert normalize_phone_number(phone) == phone


def test_normalize_phone_number_trims_whitespace():
    assert normalize_phone_number("  +7 999 123-45-67  ") == "+7 999 123-45-67"


@pytest.mark.parametrize(
    "phone",
    [
        "abcde",
        "12345abc",
        "+++++",
        "123456",
        "123+4567890",
        "++79991234567",
        "+1234567890123456",
    ],
)
def test_normalize_phone_number_rejects_invalid_values(phone):
    with pytest.raises(ValueError):
        normalize_phone_number(phone)

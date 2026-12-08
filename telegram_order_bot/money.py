from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price_minor(value: str) -> int:
    normalized = value.strip().replace(",", ".")
    try:
        amount = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError("Price must be a number, for example 199.90.") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Price must be greater than zero.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_price(minor_units: int, currency: str = "RUB") -> str:
    amount = Decimal(minor_units) / Decimal(100)
    return f"{amount:.2f} {currency}"

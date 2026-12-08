from __future__ import annotations

import re


def normalize_phone_number(value: str) -> str:
    normalized = value.strip()
    digits = re.sub(r"[^0-9]", "", normalized)
    if (
        not re.fullmatch(r"[0-9+(). -]+", normalized)
        or not 7 <= len(digits) <= 15
        or normalized.count("+") > 1
        or ("+" in normalized and not normalized.startswith("+"))
    ):
        raise ValueError("Введите корректный номер телефона (от 7 до 15 цифр).")
    return normalized

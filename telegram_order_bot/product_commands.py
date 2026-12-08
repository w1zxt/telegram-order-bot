from __future__ import annotations

from urllib.parse import urlparse

from .money import parse_price_minor


def parse_add_product_command(raw: str) -> tuple[str, int, str, str, str | None]:
    parts = [part.strip() for part in raw.split("|")]
    if len(parts) not in {3, 4, 5}:
        raise ValueError(
            "Использование: /addproduct НАЗВАНИЕ | ЦЕНА | ОПИСАНИЕ | КАТЕГОРИЯ | HTTPS_URL"
        )

    name, price_text, description = parts[:3]
    if not name or not description:
        raise ValueError("Укажите название и описание товара.")

    category = parts[3] if len(parts) >= 4 else ""
    image_url = parts[4] if len(parts) == 5 and parts[4] else None
    if image_url:
        try:
            parsed = urlparse(image_url)
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("Ссылка на изображение должна быть абсолютным HTTPS-адресом.") from exc
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or any(character.isspace() for character in image_url)
        ):
            raise ValueError("Product image URL must be an absolute HTTPS URL.")

    return name, parse_price_minor(price_text), description, category, image_url

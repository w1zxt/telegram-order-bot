from telegram_order_bot.keyboards import main_menu, phone_request_keyboard


def test_main_menu_opens_configured_telegram_mini_app():
    keyboard = main_menu("https://shop.example.com")

    button = keyboard.inline_keyboard[0][0]
    assert button.text == "Открыть магазин"
    assert button.web_app.url == "https://shop.example.com"


def test_main_menu_keeps_legacy_catalog_and_cart_without_webapp_url():
    keyboard = main_menu()

    assert keyboard.inline_keyboard[0][0].text == "🛍 Каталог"
    assert keyboard.inline_keyboard[0][0].callback_data == "catalog"
    assert keyboard.inline_keyboard[1][0].text == "🛒 Корзина"
    assert keyboard.inline_keyboard[1][0].callback_data == "cart"


def test_phone_request_keyboard_is_localized():
    keyboard = phone_request_keyboard()

    assert keyboard.keyboard[0][0].text == "Поделиться номером"

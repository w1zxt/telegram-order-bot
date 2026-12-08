import pytest

from telegram_order_bot.config import Settings


def set_required_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("BOT_TOKEN", "123456:test-token")
    monkeypatch.setenv("ADMIN_IDS", "101,202")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "store.sqlite3"))
    monkeypatch.delenv("WEBAPP_URL", raising=False)


def test_webapp_url_is_optional_for_existing_bot_users(monkeypatch, tmp_path):
    set_required_environment(monkeypatch, tmp_path)

    settings = Settings.from_env()

    assert settings.webapp_url is None


def test_webapp_url_is_trimmed_when_configured(monkeypatch, tmp_path):
    set_required_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("WEBAPP_URL", "  https://shop.example.com  ")

    settings = Settings.from_env()

    assert settings.webapp_url == "https://shop.example.com"



@pytest.mark.parametrize(
    "url",
    [
        "http://shop.example.com",
        "/shop",
        "https:///missing-host",
        "https://user:password@shop.example.com",
    ],
)
def test_webapp_url_must_be_absolute_https_without_credentials(
    monkeypatch, tmp_path, url
):
    set_required_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("WEBAPP_URL", url)

    with pytest.raises(ValueError, match="WEBAPP_URL"):
        Settings.from_env()


def test_blank_database_path_uses_the_safe_default(monkeypatch, tmp_path):
    set_required_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("DATABASE_PATH", "   ")

    settings = Settings.from_env()

    assert settings.database_path == "data/orders.sqlite3"


def test_admin_ids_must_be_positive_telegram_user_ids(monkeypatch, tmp_path):
    set_required_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("ADMIN_IDS", "-101")

    with pytest.raises(ValueError, match="positive"):
        Settings.from_env()

from __future__ import annotations

import asyncio
import importlib

import httpx
from fastapi import FastAPI


def request(app: FastAPI, method: str, url: str) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, url)

    return asyncio.run(send())


def test_api_server_can_serve_the_built_mini_app(tmp_path):
    api_main = importlib.import_module("telegram_order_bot.api_main")
    mount_frontend = getattr(api_main, "mount_frontend", None)
    assert callable(mount_frontend), "api_main.mount_frontend must serve the built React app"

    assets = tmp_path / "assets"
    assets.mkdir()
    (tmp_path / "index.html").write_text("<html>ShopBot</html>", encoding="utf-8")
    (assets / "app.js").write_text("window.shopbot = true;", encoding="utf-8")

    app = FastAPI()
    assert mount_frontend(app, tmp_path) is True

    index_response = request(app, "GET", "/")
    asset_response = request(app, "GET", "/assets/app.js")

    assert index_response.status_code == 200
    assert "ShopBot" in index_response.text
    assert asset_response.status_code == 200
    assert "window.shopbot" in asset_response.text


def test_api_server_starts_without_a_built_frontend(tmp_path):
    api_main = importlib.import_module("telegram_order_bot.api_main")
    mount_frontend = getattr(api_main, "mount_frontend", None)
    assert callable(mount_frontend), "api_main.mount_frontend must tolerate API-only deployments"

    app = FastAPI()
    assert mount_frontend(app, tmp_path) is False

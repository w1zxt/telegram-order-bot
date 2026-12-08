from __future__ import annotations

import os
from pathlib import Path

import uvicorn
from aiogram import Bot
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import create_app
from .config import Settings
from .db import StoreDB
from .notifier import TelegramOrderNotifier


def mount_frontend(app: FastAPI, dist_dir: Path) -> bool:
    """Serve the Vite build on the same origin as the authenticated API."""
    index_file = dist_dir / "index.html"
    if not index_file.is_file():
        return False

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=assets_dir),
            name="frontend-assets",
        )

    @app.get("/", include_in_schema=False)
    def frontend_index() -> FileResponse:
        return FileResponse(index_file)

    return True


def main() -> None:
    load_dotenv()
    try:
        settings = Settings.from_env()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    database = StoreDB(settings.database_path)
    database.seed_products()
    bot = Bot(token=settings.bot_token)
    app = create_app(
        settings,
        database,
        notifier=TelegramOrderNotifier(bot, settings.admin_ids, settings.currency),
    )
    frontend_dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    mount_frontend(app, frontend_dist)
    app.add_event_handler("shutdown", bot.session.close)

    uvicorn.run(
        app,
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=int(os.getenv("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()

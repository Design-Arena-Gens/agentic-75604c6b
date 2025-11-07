"""Entry point for MelodyForge Telegram bot."""

from __future__ import annotations

import logging
from telegram.ext import Application, ApplicationBuilder, Defaults

from . import database
from .config import CONFIG
from .handlers import build_handlers
from .lastfm import get_lastfm_client

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
LOGGER = logging.getLogger(__name__)


async def on_startup(app: Application) -> None:
    database.initialize_db()
    CONFIG.download_dir.mkdir(parents=True, exist_ok=True)
    await get_lastfm_client()
    LOGGER.info("MelodyForge bot is ready.")


async def on_shutdown(app: Application) -> None:
    client = await get_lastfm_client()
    await client.close()
    LOGGER.info("Shutdown complete.")


def build_application() -> Application:
    application = (
        ApplicationBuilder()
        .token(CONFIG.token)
        .defaults(Defaults())
        .post_init(on_startup)
        .post_shutdown(on_shutdown)
        .build()
    )

    for handler in build_handlers():
        application.add_handler(handler)

    return application


def main() -> None:
    application = build_application()
    application.run_polling()


if __name__ == "__main__":
    main()

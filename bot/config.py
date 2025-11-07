"""Configuration values for MelodyForge bot."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BotConfig:
    token: str = "YOUR_BOT_TOKEN"
    lastfm_api_key: str = "YOUR_LASTFM_API_KEY"
    db_path: Path = Path("users.db")
    download_dir: Path = Path("downloads")
    interactions_per_ad: int = 10
    ad_messages: tuple[str, ...] = (
        "Реклама: Попробуй наш партнёрский бот @CoolMusicBot!",
        "Реклама: Узнай о новых релизах у @FreshBeatsBot!",
        "Реклама: Лови живые концерты на @LiveGrooveBot!",
    )


CONFIG = BotConfig()


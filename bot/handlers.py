"""Telegram handlers for MelodyForge."""

from __future__ import annotations

import asyncio
import logging
import textwrap
import time
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from . import database
from .config import CONFIG
from .lastfm import get_lastfm_client
from .music import download_track, pick_ad_message

LOGGER = logging.getLogger(__name__)

MODE_BASIC = "basic"
MODE_ADVANCED = "advanced"


def build_main_menu() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("Базовый режим", callback_data="mode_basic"),
            InlineKeyboardButton("Расширенный режим", callback_data="mode_advanced"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return

    await asyncio.to_thread(database.get_or_create_user, user.id)
    await _record_interaction(user.id, context)

    message = textwrap.dedent(
        """
        🎵 Добро пожаловать в MelodyForge!

        Выберите режим работы:
        • Базовый — быстрый поиск и скачивание треков.
        • Расширенный — рекомендации, плейлисты и динамичные миксы.

        Просто отправьте название песни или артиста в выбранном режиме.
        """
    ).strip()
    await update.effective_chat.send_message(message, reply_markup=build_main_menu())


async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return
    record = await asyncio.to_thread(database.get_or_create_user, user.id)
    await update.effective_chat.send_message(
        f"Текущий режим: {'Расширенный' if record.mode == MODE_ADVANCED else 'Базовый'}",
        reply_markup=build_main_menu(),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return
    await _record_interaction(user.id, context)
    help_text = textwrap.dedent(
        """
        ℹ️ Команды MelodyForge:
        /start — приветствие и выбор режима
        /mode — показать текущий режим
        /history — последние скачанные треки

        В Базовом режиме: отправьте название трека или исполнителя, чтобы найти музыку.
        В Расширенном режиме: получайте рекомендации, тематические плейлисты и миксы по вашим предпочтениям.
        """
    ).strip()
    await update.effective_chat.send_message(help_text, reply_markup=build_main_menu())


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    if not user:
        return
    await _record_interaction(user.id, context)
    rows = await asyncio.to_thread(database.get_recent_downloads, user.id, 5)
    if not rows:
        await update.effective_chat.send_message("История скачиваний пока пуста.")
        return
    lines = [f"{idx}. {row['track_title']} — {row.get('artist') or 'Неизвестен'}" for idx, row in enumerate(rows, start=1)]
    await update.effective_chat.send_message("Последние загрузки:\n" + "\n".join(lines))


async def handle_mode_switch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data:
        return
    await query.answer()
    user = query.from_user
    if not user:
        return
    mode = MODE_ADVANCED if query.data == "mode_advanced" else MODE_BASIC
    await asyncio.to_thread(database.update_user_mode, user.id, mode)
    await _record_interaction(user.id, context)
    await query.edit_message_text(
        f"Режим обновлён: {'Расширенный' if mode == MODE_ADVANCED else 'Базовый'}.\n"
        "Отправьте название трека или исполнителя, и я подберу музыку!",
        reply_markup=build_main_menu(),
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    user = update.effective_user
    if not message or not user:
        return

    record = await asyncio.to_thread(database.get_or_create_user, user.id)
    await _record_interaction(user.id, context)

    query_text = message.text.strip()
    if not query_text:
        await message.reply_text("Введите запрос для поиска музыки.")
        return

    await message.chat.send_chat_action(action="typing")

    lastfm = await get_lastfm_client()
    results = await lastfm.search_tracks(query_text, limit=5)
    if not results:
        await message.reply_text("Ничего не нашлось, попробуйте другой запрос.")
        return

    result_buttons = []
    tokens: dict[str, dict[str, str]] = {}
    timestamp = int(time.time() * 1000)
    for idx, track in enumerate(results, start=1):
        name = track.get("name") or "Unknown track"
        artist = track.get("artist") or track.get("artist", {}).get("name", "Unknown artist")
        token = f"d{timestamp}_{idx}"
        tokens[token] = {"artist": artist, "track": name}
        result_buttons.append(
            [InlineKeyboardButton(f"⬇️ {artist} — {name}", callback_data=f"download|{token}")]
        )

    context.user_data.setdefault("downloads", {}).update(tokens)
    reply_text = "Нашёл несколько треков:\n" + "\n".join(
        [f"{idx}. {tokens[f'd{timestamp}_{idx}']['artist']} — {tokens[f'd{timestamp}_{idx}']['track']}" for idx in range(1, len(tokens) + 1)]
    )
    await message.reply_text(reply_text, reply_markup=InlineKeyboardMarkup(result_buttons))

    if record.mode == MODE_ADVANCED:
        await _handle_advanced_recommendations(message, context, results, query_text, user.id)
    else:
        LOGGER.debug("Basic mode search completed for user %s", user.id)


async def _handle_advanced_recommendations(message, context, results, query_text: str, user_id: int) -> None:
    top_track = results[0]
    artist_name = _extract_artist(top_track)
    track_name = top_track.get("name", "Unknown track")

    try:
        lastfm = await get_lastfm_client()
        similar_tracks = await lastfm.get_similar_tracks(artist_name, track_name, limit=5)
        mixes = await _generate_mix(lastfm, artist_name)
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("Recommendation failure: %s", exc)
        await message.reply_text("Не удалось получить рекомендации сейчас, попробуйте позже.")
        return

    recommendations = [
        f"• {item.get('artist', {}).get('name', item.get('artist'))} — {item.get('name')}"
        for item in similar_tracks[:5]
        if item
    ]

    mixes_lines = [f"• {artist} — {track}" for artist, track in mixes]

    recommendation_text = textwrap.dedent(
        f"""
        🔥 Рекомендации по мотивам «{artist_name} — {track_name}»:
        {chr(10).join(recommendations) or 'Нет похожих треков'}

        🌀 Микс дня:
        {chr(10).join(mixes_lines) or 'Добавьте любимых артистов, чтобы получить персональный микс'}
        """
    ).strip()

    await message.reply_text(recommendation_text)

    await asyncio.to_thread(_update_preferences_with_artist, user_id, artist_name)


def _extract_artist(track: dict[str, Any]) -> str:
    if "artist" in track and isinstance(track["artist"], dict):
        return track["artist"].get("name", "Unknown artist")
    return track.get("artist") or "Unknown artist"


async def _generate_mix(client, artist_name: str) -> list[tuple[str, str]]:
    top_tracks = await client.get_artist_top_tracks(artist_name, limit=3)
    tag_based = await client.get_tag_top_tracks(tag=artist_name.split()[0], limit=2)
    mix: list[tuple[str, str]] = []

    for track in top_tracks or []:
        mix.append((_extract_artist(track), track.get("name", "Unknown track")))
    for track in tag_based or []:
        mix.append((_extract_artist(track), track.get("name", "Unknown track")))

    unique_mix = []
    seen = set()
    for artist, title in mix:
        key = (artist, title)
        if key not in seen:
            unique_mix.append(key)
            seen.add(key)
    return unique_mix[:5]


def _update_preferences_with_artist(user_id: int, artist: str) -> None:
    record = database.get_or_create_user(user_id)
    favorites = record.preferences.get("favorite_artists", [])
    if artist not in favorites:
        favorites.append(artist)
        database.update_preferences(user_id, {"favorite_artists": favorites[-15:]})


async def handle_download_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data:
        return
    await query.answer()

    user = query.from_user
    if not user:
        return

    _, token = query.data.split("|", 1)
    track_info = context.user_data.get("downloads", {}).get(token)
    if not track_info:
        await query.edit_message_text("Запрос устарел, попробуйте выполнить поиск снова.")
        return

    artist = track_info["artist"]
    track = track_info["track"]
    search_query = f"{artist} - {track}"

    await query.edit_message_text(f"⬇️ Загружаю: {artist} — {track}")

    try:
        path, info = await download_track(search_query)
    except Exception:
        await query.edit_message_text("Не удалось скачать трек. Попробуйте позже.")
        return

    await _record_interaction(user.id, context)

    caption = f"{artist} — {track}"
    with path.open("rb") as audio_file:
        await context.bot.send_audio(
            chat_id=query.message.chat_id,
            audio=audio_file,
            title=track,
            performer=artist,
            caption=caption,
        )
    await asyncio.to_thread(database.log_download, user.id, track, artist, info.get("webpage_url"))

    try:
        path.unlink(missing_ok=True)
    except Exception:  # pragma: no cover
        LOGGER.debug("Failed to remove temporary file %s", path)


async def _record_interaction(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> None:
    await asyncio.to_thread(database.increment_interactions, user_id)
    should_ad = await asyncio.to_thread(database.should_show_ad, user_id, CONFIG.interactions_per_ad)
    if should_ad:
        await context.bot.send_message(chat_id=user_id, text=pick_ad_message())


def build_handlers() -> list:
    return [
        CommandHandler("start", start),
        CommandHandler("help", help_command),
        CommandHandler("mode", mode_command),
        CommandHandler("history", history_command),
        CallbackQueryHandler(handle_mode_switch, pattern="^mode_"),
        CallbackQueryHandler(handle_download_callback, pattern="^download\\|"),
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text),
    ]

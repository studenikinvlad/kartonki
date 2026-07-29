"""
bot.py — Единый экземпляр бота
"""

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from .config import BOT_TOKEN

# ✅ ЕДИНСТВЕННЫЙ ЭКЗЕМПЛЯР БОТА
bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)
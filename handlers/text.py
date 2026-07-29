"""Обработка обычных текстовых сообщений вне групп."""

from aiogram import F
from aiogram.types import Message
from aiogram import Router

router = Router()

@router.message(F.text)
async def handle_text(message: Message):
    if message.text and message.text.startswith("/"):
        return
    
    if message.chat.type in ["group", "supergroup"]:
        return
    
    await message.answer("🃏 Добавьте меня в группу для дуэлей!\nКоманды: /duel, /top, /whoami")

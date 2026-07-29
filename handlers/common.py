"""Общие зависимости, состояние дуэлий и игровые утилиты."""

import random
import logging
import asyncio
from typing import Dict, List, Optional
from core.bot import bot
from core.sticker_manager import StickerManager

logger = logging.getLogger(__name__)

# ✅ СОЗДАЕМ МЕНЕДЖЕР СТИКЕРОВ
sticker_mgr = StickerManager(bot)

# Хранилища данных
active_duels: Dict[str, dict] = {}
waiting_players: Dict[int, dict] = {}
player_stats: Dict[int, dict] = {}  # ← ДОБАВЛЯЕМ

# Таймауты для дуэлей
duel_timeout_tasks: Dict[str, asyncio.Task] = {}

# --- КОЛЛЕКЦИЯ КАРТ (9 ШТУК) ---
ALL_CARDS = [
    {"type": "rock", "name": "rock_design1", "display": "🗿 Камень 1", "emoji": "🗿"},
    {"type": "rock", "name": "rock_design2", "display": "🗿 Камень 2", "emoji": "🗿"},
    {"type": "rock", "name": "rock_design3", "display": "🗿 Камень 3", "emoji": "🗿"},
    {"type": "paper", "name": "paper_design1", "display": "📄 Бумага 1", "emoji": "📄"},
    {"type": "paper", "name": "paper_design2", "display": "📄 Бумага 2", "emoji": "📄"},
    {"type": "paper", "name": "paper_design3", "display": "📄 Бумага 3", "emoji": "📄"},
    {"type": "scissors", "name": "scissors_design1", "display": "✂️ Ножницы 1", "emoji": "✂️"},
    {"type": "scissors", "name": "scissors_design2", "display": "✂️ Ножницы 2", "emoji": "✂️"},
    {"type": "scissors", "name": "scissors_design3", "display": "✂️ Ножницы 3", "emoji": "✂️"},
]

# --- МАППИНГ ЭМОДЗИ ЗАГЛУШЕК ---
BACK_EMOJI_MAP = {
    "🔴": "rock",
    "🔵": "paper",
    "🟢": "scissors"
}

def generate_deck() -> List[Dict]:
    available_cards = ALL_CARDS.copy()
    random.shuffle(available_cards)
    return available_cards[:5]

def get_card_type(card: Dict) -> str:
    return card.get("type", "unknown")

def get_card_display(card: Dict) -> str:
    return card.get("display", card.get("name", "🃏"))

def get_winner(p1_type: str, p2_type: str) -> int:
    if p1_type == p2_type:
        return 0
    if p1_type == "rock" and p2_type == "scissors":
        return 1
    if p2_type == "rock" and p1_type == "scissors":
        return 2
    if p1_type == "scissors" and p2_type == "paper":
        return 1
    if p2_type == "scissors" and p1_type == "paper":
        return 2
    if p1_type == "paper" and p2_type == "rock":
        return 1
    if p2_type == "paper" and p1_type == "rock":
        return 2
    return 0

def get_card_emoji(card_type: str) -> str:
    emojis = {
        "rock": "🗿",
        "paper": "📄",
        "scissors": "✂️"
    }
    return emojis.get(card_type, "🃏")

async def create_collection_sticker_pack(user_id: int):
    """Создает стикерпак с коллекцией игрока"""
    from database import get_player_collection
    
    collection = get_player_collection(user_id)
    if not collection:
        logger.warning(f"⚠️ У игрока {user_id} нет карт для стикерпака")
        return None
    
    # Преобразуем в формат, который ожидает sticker_manager
    cards = []
    for card in collection:
        cards.append({
            "type": card["card_type"],
            "name": card["name"],
            "display": card["display_name"],
            "emoji": card["emoji"]
        })
    
    set_name = await sticker_mgr.create_collection_pack(user_id, cards)
    return set_name



async def edit_status_message(chat_id: int, message_id: int, text: str):
    """Редактирует статусное сообщение"""
    if not message_id:
        return
    try:
        await bot.edit_message_text(
            text,
            chat_id=chat_id,
            message_id=message_id,
            parse_mode="HTML"
        )
    except Exception as e:
        logger.warning(f"⚠️ Не удалось отредактировать сообщение: {e}")

async def handle_turn_complete(duel_id: str, chat_id: int, player_name: str, next_player_name: str):
    """Обновляет сообщение при завершении хода"""
    session = active_duels.get(duel_id)
    if not session or not session.get("status_message_id"):
        return
    
    try:
        # Определяем эмодзи для следующего игрока
        if session["phase"] == "player2_turn":
            player_emoji = "🔴"
        else:
            player_emoji = "🔵"
        
        text = (
            f"✅ <b>{player_name}</b> завершил ход!\n\n"
            f"{player_emoji} <b>Теперь ход {next_player_name}</b>!\n"
            f"Отправьте 3 заглушки 🃏\n"
            f"Прогресс: 0/3 ▱▱▱\n\n"
            f"<i>⏳ Ожидание хода...</i>"
        )
        
        await bot.edit_message_text(
            text,
            chat_id=chat_id,
            message_id=session["status_message_id"],
            parse_mode="HTML"
        )
        
    except Exception as e:
        logger.warning(f"⚠️ Не удалось обновить статус при завершении хода: {e}")
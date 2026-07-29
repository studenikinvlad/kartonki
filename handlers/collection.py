"""
collection.py — Управление коллекциями карт
"""

import random
import logging
from typing import List, Dict, Optional
from aiogram import F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ParseMode
from aiogram import Router
from database import (
    get_all_cards,
    get_player_collection,
    get_card_by_id,
    add_card_to_collection,
    toggle_favorite_card,
    get_collection_stats
)
from core.bot import bot
from .common import logger

router = Router()

# Редкости и их веса для выпадения
RARITY_WEIGHTS = {
    "common": 50,
    "rare": 30,
    "epic": 15,
    "legendary": 5
}

RARITY_COLORS = {
    "common": "⬜",
    "rare": "🟦",
    "epic": "🟪",
    "legendary": "🌟"
}

RARITY_NAMES = {
    "common": "Обычная",
    "rare": "Редкая",
    "epic": "Эпическая",
    "legendary": "Легендарная"
}


def get_available_cards_by_rarity(rarity: str = None) -> List[Dict]:
    """Возвращает карты определенной редкости"""
    all_cards = get_all_cards()
    if rarity:
        return [c for c in all_cards if c["rarity"] == rarity]
    return all_cards


def open_card_pack(user_id: int, pack_type: str = "common") -> List[Dict]:
    """
    Открывает пачку карт.
    
    pack_type: 'common', 'rare', 'epic', 'legendary'
    Возвращает список полученных карт
    """
    all_cards = get_all_cards()
    if not all_cards:
        return []
    
    # Количество карт в пачке
    pack_sizes = {
        "common": 3,
        "rare": 3,
        "epic": 4,
        "legendary": 5
    }
    
    size = pack_sizes.get(pack_type, 3)
    obtained = []
    
    # Определяем редкости для пачки
    if pack_type == "common":
        rarities = ["common"] * size
    elif pack_type == "rare":
        rarities = ["common", "common", "rare"]
    elif pack_type == "epic":
        rarities = ["common", "rare", "rare", "epic"]
    elif pack_type == "legendary":
        rarities = ["common", "rare", "epic", "legendary", "legendary"]
    else:
        rarities = ["common"] * size
    
    for rarity in rarities:
        # Выбираем случайную карту этой редкости
        available = [c for c in all_cards if c["rarity"] == rarity]
        if available:
            card = random.choice(available)
            add_card_to_collection(user_id, card["card_id"])
            obtained.append(card)
    
    return obtained


def get_player_collection_stats(user_id: int) -> Dict:
    """Получает статистику коллекции игрока"""
    collection = get_player_collection(user_id)
    stats = get_collection_stats(user_id)
    
    # Добавляем информацию о процентах
    all_cards = get_all_cards()
    total_available = len(all_cards)
    
    by_rarity = {}
    for card in all_cards:
        rarity = card["rarity"]
        if rarity not in by_rarity:
            by_rarity[rarity] = {"total": 0, "owned": 0}
        by_rarity[rarity]["total"] += 1
    
    for card in collection:
        rarity = card["rarity"]
        if rarity in by_rarity:
            by_rarity[rarity]["owned"] += 1
    
    stats["total_available"] = total_available
    stats["progress"] = round(stats["total"] / total_available * 100, 1) if total_available > 0 else 0
    stats["by_rarity"] = by_rarity
    
    return stats


def format_collection_message(user_id: int) -> str:
    """Форматирует сообщение с коллекцией игрока"""
    collection = get_player_collection(user_id)
    stats = get_player_collection_stats(user_id)
    
    if not collection:
        return "📭 Ваша коллекция пуста. Открывайте пачки с картами!"
    
    # Группируем по редкости
    grouped = {}
    for card in collection:
        rarity = card["rarity"]
        if rarity not in grouped:
            grouped[rarity] = []
        grouped[rarity].append(card)
    
    text = "🎴 <b>Ваша коллекция карт</b>\n\n"
    
    # Статистика
    text += (
        f"📊 Всего: {stats['total']}/{stats['total_available']} ({stats['progress']}%)\n"
        f"⭐ Избранных: {stats['favorites']}\n\n"
    )
    
    # Карты по редкостям
    for rarity in ["legendary", "epic", "rare", "common"]:
        if rarity not in grouped:
            continue
        
        color = RARITY_COLORS.get(rarity, "⬜")
        name = RARITY_NAMES.get(rarity, rarity)
        cards = grouped[rarity]
        
        text += f"{color} <b>{name}</b> ({len(cards)} шт.)\n"
        
        for card in cards[:10]:  # Показываем первые 10
            favorite = "⭐ " if card["is_favorite"] else ""
            quantity = f" x{card['quantity']}" if card['quantity'] > 1 else ""
            text += f"  {favorite}{card['emoji']} {card['display_name']}{quantity}\n"
        
        if len(cards) > 10:
            text += f"  ... и еще {len(cards) - 10} карт\n"
        
        text += "\n"
    
    return text


# ============ CALLBACK HANDLERS ============

@router.callback_query(F.data == "view_collection")
async def callback_view_collection(callback: CallbackQuery):
    """Показывает коллекцию игрока"""
    logger.info(f"📥 view_collection от {callback.from_user.id}")
    user_id = callback.from_user.id
    
    text = format_collection_message(user_id)
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐ Избранное", callback_data="view_favorites"),
                InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_collection")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_profile")
            ]
        ]
    )
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    await callback.answer()


@router.callback_query(F.data == "view_favorites")
async def callback_view_favorites(callback: CallbackQuery):
    """Показывает избранные карты"""
    logger.info(f"📥 view_favorites от {callback.from_user.id}")
    user_id = callback.from_user.id
    collection = get_player_collection(user_id)
    favorites = [c for c in collection if c["is_favorite"]]
    
    if not favorites:
        await callback.answer("У вас нет избранных карт")
        return
    
    text = "⭐ <b>Избранные карты</b>\n\n"
    for card in favorites:
        text += f"  {card['emoji']} {card['display_name']} ({RARITY_NAMES.get(card['rarity'], '')})\n"
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="view_collection")]
        ]
    )
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    await callback.answer()


@router.callback_query(F.data == "refresh_collection")
async def callback_refresh_collection(callback: CallbackQuery):
    """Обновляет отображение коллекции"""
    logger.info(f"📥 refresh_collection от {callback.from_user.id}")
    await callback_view_collection(callback)


@router.callback_query(F.data == "open_pack")
async def callback_open_pack(callback: CallbackQuery):
    """Открывает пачку с картами"""
    logger.info(f"📥 open_pack от {callback.from_user.id}")
    user_id = callback.from_user.id
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📦 Обычная пачка", callback_data="open_pack_common"),
                InlineKeyboardButton(text="📦 Редкая пачка", callback_data="open_pack_rare")
            ],
            [
                InlineKeyboardButton(text="📦 Эпическая пачка", callback_data="open_pack_epic"),
                InlineKeyboardButton(text="🌟 Легендарная пачка", callback_data="open_pack_legendary")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_profile")
            ]
        ]
    )
    
    await callback.message.edit_text(
        "📦 <b>Открыть пачку с картами</b>\n\n"
        "Выберите тип пачки:\n\n"
        "📦 Обычная — 3 обычные карты\n"
        "📦 Редкая — 2 обычные + 1 редкая\n"
        "📦 Эпическая — 1 обычная + 2 редкие + 1 эпическая\n"
        "🌟 Легендарная — 1 обычная + 1 редкая + 1 эпическая + 2 легендарные",
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML
    )
    await callback.answer()


@router.callback_query(F.data.startswith("open_pack_"))
async def callback_open_pack_type(callback: CallbackQuery):
    """Открывает пачку определенного типа"""
    logger.info(f"📥 open_pack_ от {callback.from_user.id}")
    user_id = callback.from_user.id
    pack_type = callback.data.replace("open_pack_", "")
    
    cards = open_card_pack(user_id, pack_type)
    
    if not cards:
        await callback.answer("❌ Не удалось открыть пачку")
        return
    
    text = "🎉 <b>Вы открыли пачку!</b>\n\n"
    
    for card in cards:
        color = RARITY_COLORS.get(card["rarity"], "⬜")
        name = RARITY_NAMES.get(card["rarity"], "")
        text += f"{color} {card['emoji']} {card['display_name']} <i>({name})</i>\n"
    
    text += f"\n📊 Всего карт: {len(cards)}"
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📦 Открыть еще", callback_data="open_pack"),
                InlineKeyboardButton(text="🎴 Коллекция", callback_data="view_collection")
            ],
            [
                InlineKeyboardButton(text="🔙 В профиль", callback_data="back_to_profile")
            ]
        ]
    )
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    await callback.answer()


@router.callback_query(F.data == "view_top")
async def callback_view_top(callback: CallbackQuery):
    """Показывает топ игроков"""
    logger.info(f"📥 view_top от {callback.from_user.id}")
    from database import get_top_players
    
    top_players = get_top_players(10)
    
    if not top_players:
        await callback.answer("❌ Топ пока пуст")
        return
    
    text = "🏆 <b>Топ игроков</b>\n\n"
    medals = ["🥇", "🥈", "🥉"]
    
    for i, player in enumerate(top_players, 1):
        medal = medals[i-1] if i <= 3 else f"{i}."
        name = player['first_name'] or f"Игрок {player['user_id']}"
        
        total = player['wins'] + player['losses'] + player['draws']
        win_rate = (player['wins'] / total * 100) if total > 0 else 0
        
        text += (
            f"{medal} <b>{name}</b>\n"
            f"  🏆 {player['wins']} побед | 📊 {win_rate:.1f}%\n\n"
        )
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_profile")]
        ]
    )
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    await callback.answer()
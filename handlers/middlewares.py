"""
middlewares.py — автоматическая регистрация игрока в БД.
"""

import traceback
import asyncio
from typing import Callable, Dict, Any, Awaitable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from database import get_or_create_player, update_player_collection_pack, get_player_collection, get_player_collection_pack
from .common import logger, sticker_mgr, bot


class PlayerRegistrationMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")

        if user is not None and not user.is_bot:
            try:
                player = get_or_create_player(
                    user_id=user.id,
                    username=user.username,
                    first_name=user.first_name,
                    last_name=user.last_name,
                )
                
                # Если у игрока нет стикерпака коллекции, создаем
                if not player.get("collection_pack"):
                    asyncio.create_task(create_collection_pack(user.id))
                    
            except Exception as e:
                logger.error(
                    f"❌ Не удалось зарегистрировать игрока {user.id}: {e}\n"
                    f"{traceback.format_exc()}"
                )

        return await handler(event, data)


async def create_collection_pack(user_id: int):
    """Создает стикерпак коллекции для игрока"""
    try:
        collection = get_player_collection(user_id)
        if not collection:
            logger.warning(f"⚠️ У игрока {user_id} нет карт для стикерпака")
            return
        
        cards = []
        for card in collection:
            cards.append({
                "type": card["card_type"],
                "name": card["name"],
                "display": card["display_name"],
                "emoji": card["emoji"]
            })
        
        # Проверяем, есть ли уже стикерпак
        old_pack = get_player_collection_pack(user_id)
        if old_pack:
            await sticker_mgr.delete_pack(old_pack)
            logger.info(f"🔄 Удален старый стикерпак {old_pack}")
        
        # Создаем новый стикерпак
        pack_name = await sticker_mgr.create_collection_pack(user_id, cards)
        
        if pack_name:
            update_player_collection_pack(user_id, pack_name)
            logger.info(f"✅ Стикерпак коллекции создан для {user_id}: {pack_name}")
            
    except Exception as e:
        logger.error(f"❌ Ошибка создания стикерпака коллекции для {user_id}: {e}")
        import traceback
        logger.error(traceback.format_exc())
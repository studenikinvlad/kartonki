"""
sticker_manager.py — Управление стикерпаками
"""

import random
import string
import os
import logging
from typing import List, Dict
from aiogram.types import InputSticker
from aiogram.enums import StickerFormat
from aiogram.types.input_file import FSInputFile
from .config import CARDS_PATH, BACKS_PATH

logger = logging.getLogger(__name__)

class StickerManager:
    def __init__(self, bot):
        self.bot = bot
        self.bot_username = None
        
        self.card_types = {
            "rock": {
                "emoji": "🗿", 
                "name": "Камень",
                "back_emoji": "🔴",
                "back_file": os.path.join(BACKS_PATH, "rock_back.png")
            },
            "paper": {
                "emoji": "📄", 
                "name": "Бумага",
                "back_emoji": "🔵",
                "back_file": os.path.join(BACKS_PATH, "paper_back.png")
            },
            "scissors": {
                "emoji": "✂️", 
                "name": "Ножницы",
                "back_emoji": "🟢",
                "back_file": os.path.join(BACKS_PATH, "scissors_back.png")
            }
        }
        
        # Путь к заглушке для коллекции (0.png в папке cards)
        self.empty_sticker = os.path.join(CARDS_PATH, "0.png")
        logger.info(f"📁 Путь к заглушке: {self.empty_sticker}")

    async def get_bot_username(self):
        if not self.bot_username:
            me = await self.bot.get_me()
            self.bot_username = me.username
        return self.bot_username

    async def create_duel_pack(self, user_id: int, cards: List[Dict]) -> str:
        """Создает стикерпак для дуэли с 5 картами."""
        bot_username = await self.get_bot_username()
        
        random_part = self._random_suffix()
        set_name = f"duel_{user_id}_{random_part}_by_{bot_username}"
        set_name = ''.join(c for c in set_name if c.isalnum() or c == '_')
        set_name = set_name[:64]
        
        if not set_name.endswith(f"_by_{bot_username}"):
            set_name = f"duel_{user_id}_{random_part}_by_{bot_username}"[:64]
        
        logger.info(f"📦 Создание стикерпака дуэли: {set_name}")
        
        stickers = []
        
        # Ряд 1: 5 заглушек
        for card in cards:
            card_type = card["type"]
            back_emoji = self.card_types[card_type]["back_emoji"]
            back_file = self.card_types[card_type]["back_file"]
            
            if os.path.exists(back_file):
                stickers.append(InputSticker(
                    sticker=FSInputFile(back_file),
                    format=StickerFormat.STATIC,
                    emoji_list=[back_emoji]
                ))
            else:
                logger.warning(f"⚠️ Файл не найден: {back_file}")
                stickers.append(InputSticker(
                    sticker=FSInputFile(self.empty_sticker) if os.path.exists(self.empty_sticker) else None,
                    format=StickerFormat.STATIC,
                    emoji_list=[back_emoji]
                ))
        
        # Ряд 2: Part1
        for card in cards:
            card_type = card["type"]
            card_name = card["name"]
            card_folder = os.path.join(CARDS_PATH, card_type, card_name)
            part1_file = os.path.join(card_folder, "part1.png")
            
            emoji = self.card_types[card_type]["emoji"]
            
            if os.path.exists(part1_file):
                stickers.append(InputSticker(
                    sticker=FSInputFile(part1_file),
                    format=StickerFormat.STATIC,
                    emoji_list=[emoji]
                ))
            else:
                logger.warning(f"⚠️ Файл не найден: {part1_file}")
                stickers.append(InputSticker(
                    sticker=FSInputFile(self.empty_sticker) if os.path.exists(self.empty_sticker) else None,
                    format=StickerFormat.STATIC,
                    emoji_list=[emoji]
                ))
        
        # Ряд 3: Part2
        for card in cards:
            card_type = card["type"]
            card_name = card["name"]
            card_folder = os.path.join(CARDS_PATH, card_type, card_name)
            part2_file = os.path.join(card_folder, "part2.png")
            
            emoji = self.card_types[card_type]["emoji"]
            
            if os.path.exists(part2_file):
                stickers.append(InputSticker(
                    sticker=FSInputFile(part2_file),
                    format=StickerFormat.STATIC,
                    emoji_list=[emoji]
                ))
            else:
                logger.warning(f"⚠️ Файл не найден: {part2_file}")
                stickers.append(InputSticker(
                    sticker=FSInputFile(self.empty_sticker) if os.path.exists(self.empty_sticker) else None,
                    format=StickerFormat.STATIC,
                    emoji_list=[emoji]
                ))
        
        try:
            await self.bot.create_new_sticker_set(
                user_id=user_id,
                name=set_name,
                title=f"Дуэль #{user_id}",
                stickers=stickers,
                sticker_type="regular"
            )
            logger.info(f"✅ Стикерпак дуэли создан: {set_name}")
            return set_name
        except Exception as e:
            logger.error(f"❌ Ошибка создания стикерпака дуэли: {e}")
            simple_name = f"duel_{user_id}_{random_part}"[:64]
            
            try:
                await self.bot.create_new_sticker_set(
                    user_id=user_id,
                    name=simple_name,
                    title=f"Дуэль #{user_id}",
                    stickers=stickers,
                    sticker_type="regular"
                )
                logger.info(f"✅ Стикерпак дуэли создан (упрощенное имя): {simple_name}")
                return simple_name
            except Exception as e2:
                logger.error(f"❌ Ошибка создания стикерпака дуэли (упрощенное имя): {e2}")
                return set_name

    async def create_collection_pack(self, user_id: int, cards: List[Dict]) -> str:
        """
        Создает стикерпак с коллекцией карт игрока.
        Использует ТЕ ЖЕ ФАЙЛЫ, что и дуэль.
        
        Порядок стикеров:
        Ряд 1: part1 всех карт (максимум 5 в ряду)
        Ряд 2: part2 всех карт (максимум 5 в ряду)
        Ряд 3: part1 следующих карт (если есть)
        Ряд 4: part2 следующих карт (если есть)
        """
        bot_username = await self.get_bot_username()
        user = await self.bot.get_chat(user_id)
        
        random_part = self._random_suffix()
        username = user.username or f"user_{user_id}"
        
        set_name = f"cards_{user_id}_{random_part}_by_{bot_username}"
        set_name = ''.join(c for c in set_name if c.isalnum() or c == '_')
        set_name = set_name[:64]
        
        if not set_name.endswith(f"_by_{bot_username}"):
            set_name = f"cards_{user_id}_{random_part}_by_{bot_username}"[:64]
        
        logger.info(f"📦 Создание стикерпака коллекции: {set_name}")
        logger.info(f"   Карт в коллекции: {len(cards)}")
        
        # Удаляем старый стикерпак если есть
        existing = await self._get_sticker_set(set_name)
        if existing:
            await self.delete_pack(set_name)
            logger.info(f"🔄 Старый стикерпак удален, создаем новый")
        
        stickers = []
        cards_per_row = 5
        total_cards = len(cards)
        
        # Проверяем существование файла заглушки
        empty_file = self.empty_sticker if os.path.exists(self.empty_sticker) else None
        if not empty_file:
            logger.warning(f"⚠️ Файл заглушки не найден: {self.empty_sticker}, используем rock_back")
            empty_file = self.card_types["rock"]["back_file"]
        
        # Разбиваем карты на группы по 5
        for group_index in range(0, total_cards, cards_per_row):
            group_cards = cards[group_index:group_index + cards_per_row]
            
            # РЯД: part1 всех карт в группе
            for card in group_cards:
                card_type = card["type"]
                card_name = card["name"]
                card_folder = os.path.join(CARDS_PATH, card_type, card_name)
                part1_file = os.path.join(card_folder, "part1.png")
                emoji = self.card_types[card_type]["emoji"]
                
                if os.path.exists(part1_file):
                    stickers.append(InputSticker(
                        sticker=FSInputFile(part1_file),
                        format=StickerFormat.STATIC,
                        emoji_list=[emoji]
                    ))
                else:
                    logger.warning(f"⚠️ Файл не найден: {part1_file}")
                    stickers.append(InputSticker(
                        sticker=FSInputFile(empty_file),
                        format=StickerFormat.STATIC,
                        emoji_list=["⬜"]
                    ))
            
            # Заглушки для пустых мест в ряду part1 (используем 0.png)
            if len(group_cards) < cards_per_row:
                for _ in range(cards_per_row - len(group_cards)):
                    stickers.append(InputSticker(
                        sticker=FSInputFile(empty_file),
                        format=StickerFormat.STATIC,
                        emoji_list=["⬜"]
                    ))
            
            # РЯД: part2 всех карт в группе
            for card in group_cards:
                card_type = card["type"]
                card_name = card["name"]
                card_folder = os.path.join(CARDS_PATH, card_type, card_name)
                part2_file = os.path.join(card_folder, "part2.png")
                emoji = self.card_types[card_type]["emoji"]
                
                if os.path.exists(part2_file):
                    stickers.append(InputSticker(
                        sticker=FSInputFile(part2_file),
                        format=StickerFormat.STATIC,
                        emoji_list=[emoji]
                    ))
                else:
                    logger.warning(f"⚠️ Файл не найден: {part2_file}")
                    stickers.append(InputSticker(
                        sticker=FSInputFile(empty_file),
                        format=StickerFormat.STATIC,
                        emoji_list=["⬜"]
                    ))
            
            # Заглушки для пустых мест в ряду part2 (используем 0.png)
            if len(group_cards) < cards_per_row:
                for _ in range(cards_per_row - len(group_cards)):
                    stickers.append(InputSticker(
                        sticker=FSInputFile(empty_file),
                        format=StickerFormat.STATIC,
                        emoji_list=["⬜"]
                    ))
        
        # Ограничиваем количество стикеров (Telegram лимит)
        if len(stickers) > 120:
            logger.warning(f"⚠️ Слишком много стикеров ({len(stickers)}), берем первые 120")
            stickers = stickers[:120]
        
        logger.info(f"   Всего стикеров: {len(stickers)}")
        
        try:
            await self.bot.create_new_sticker_set(
                user_id=user_id,
                name=set_name,
                title=f"Коллекция @{username}",
                stickers=stickers,
                sticker_type="regular"
            )
            logger.info(f"✅ Стикерпак коллекции создан: {set_name}")
            return set_name
        except Exception as e:
            logger.error(f"❌ Ошибка создания стикерпака коллекции: {e}")
            
            # Пробуем с упрощенным именем
            simple_name = f"col_{user_id}_{random_part}_by_{bot_username}"[:64]
            try:
                await self.bot.create_new_sticker_set(
                    user_id=user_id,
                    name=simple_name,
                    title=f"Коллекция @{username}",
                    stickers=stickers[:30],
                    sticker_type="regular"
                )
                logger.info(f"✅ Стикерпак коллекции создан (упрощенный): {simple_name}")
                return simple_name
            except Exception as e2:
                logger.error(f"❌ Не удалось создать стикерпак коллекции: {e2}")
                return None

    async def _get_sticker_set(self, set_name: str):
        """Проверяет, существует ли стикерпак"""
        try:
            return await self.bot.get_sticker_set(set_name)
        except:
            return None

    async def delete_pack(self, set_name: str):
        if not set_name:
            return
        try:
            await self.bot.delete_sticker_set(set_name)
            logger.info(f"✅ Стикерпак {set_name} удален")
        except Exception as e:
            logger.warning(f"⚠️ Не удалось удалить {set_name}: {e}")

    @staticmethod
    def _random_suffix() -> str:
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
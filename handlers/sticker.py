"""Обработка отправленных игровых стикеров."""

from aiogram import F
from aiogram.types import Message
from aiogram.enums import ParseMode
from aiogram import Router
from .common import (
    active_duels, 
    bot, 
    logger, 
    get_card_display,
    BACK_EMOJI_MAP,
    edit_status_message,
    handle_turn_complete
)
from .duel import update_status, reveal_duel

router = Router()

@router.message(F.sticker)
async def handle_sticker(message: Message):
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id
        sticker = message.sticker
        
        # --- 1. ИЩЕМ АКТИВНУЮ ДУЭЛЬ ---
        active_duel = None
        duel_id = None
        
        for d_id, session in active_duels.items():
            if (session["chat_id"] == chat_id and 
                session["phase"] in ["player1_turn", "player2_turn"] and
                user_id in [session["player1"], session["player2"]]):
                active_duel = session
                duel_id = d_id
                break
        
        if not active_duel:
            return
        
        # --- 2. ПРОВЕРЯЕМ, ЧЕЙ СЕЙЧАС ХОД ---
        if active_duel["phase"] == "player1_turn":
            if user_id != active_duel["player1"]:
                # Редактируем статусное сообщение с предупреждением
                await edit_status_message(chat_id, active_duel.get("status_message_id"), 
                    "⏳ Сейчас ход другого игрока! Подождите.")
                await message.delete()
                return
            slots_key = "p1_slots"
            deck_key = "p1_deck"
            set_key = "p1_set"
            used_slots_key = "p1_used_positions"
        else:
            if user_id != active_duel["player2"]:
                await edit_status_message(chat_id, active_duel.get("status_message_id"),
                    "⏳ Сейчас ход другого игрока! Подождите.")
                await message.delete()
                return
            slots_key = "p2_slots"
            deck_key = "p2_deck"
            set_key = "p2_set"
            used_slots_key = "p2_used_positions"
        
        # --- 3. ПРОВЕРЯЕМ СТИКЕРПАК ---
        if not active_duel[set_key]:
            await edit_status_message(chat_id, active_duel.get("status_message_id"),
                "❌ Стикерпак еще не создан!")
            await message.delete()
            return
        
        # --- 4. ПРОВЕРЯЕМ, ЧТО СТИКЕР ИЗ ПРАВИЛЬНОГО ПАКА ---
        if sticker.set_name != active_duel[set_key]:
            await edit_status_message(chat_id, active_duel.get("status_message_id"),
                "❌ Используйте свою заглушку из своего стикерпака!")
            await message.delete()
            return
        
        if len(active_duel[slots_key]) >= 3:
            await edit_status_message(chat_id, active_duel.get("status_message_id"),
                "✅ Вы уже сделали 3 хода!")
            await message.delete()
            return
        
        # --- 5. ПРОВЕРЯЕМ, НЕ ИСПОЛЬЗОВАНА ЛИ УЖЕ ЭТА ЗАГЛУШКА ---
        sticker_file_id = sticker.file_id
        for slot in active_duel[slots_key]:
            if slot.get("sticker_file_id") == sticker_file_id:
                await edit_status_message(chat_id, active_duel.get("status_message_id"),
                    "❌ Эта заглушка уже была использована!\nВыберите другую заглушку.")
                await message.delete()
                return
        
        # --- 6. ОПРЕДЕЛЯЕМ ТИП КАРТЫ ПО ЭМОДЗИ ЗАГЛУШКИ ---
        sticker_emoji = sticker.emoji
        
        if sticker_emoji not in BACK_EMOJI_MAP:
            await edit_status_message(chat_id, active_duel.get("status_message_id"),
                "❌ <b>Это не заглушка!</b>\n\n"
                "Используйте заглушки из первого ряда:\n"
                "🔴 — Камень\n"
                "🔵 — Бумага\n"
                "🟢 — Ножницы")
            await message.delete()
            return
        
        card_type = BACK_EMOJI_MAP[sticker_emoji]
        logger.info(f"   🎯 Выбрана заглушка {sticker_emoji} → {card_type}")
        
        # --- 7. ИЩЕМ ДОСТУПНУЮ КАРТУ ЭТОГО ТИПА ---
        deck = active_duel[deck_key]
        used_positions = active_duel.get(used_slots_key, [])
        
        available_cards = []
        for i, card in enumerate(deck):
            if card["type"] == card_type and i not in used_positions:
                available_cards.append(i)
        
        if not available_cards:
            remaining_cards = []
            for i, card in enumerate(deck):
                if i not in used_positions:
                    remaining_cards.append(card["display"])
            
            remaining_text = ", ".join(remaining_cards) if remaining_cards else "нет"
            
            await edit_status_message(chat_id, active_duel.get("status_message_id"),
                f"❌ У вас больше нет карт типа <b>{card_type}</b>!\n\n"
                f"Выберите другую заглушку.")
            await message.delete()
            return
        
        card_index = available_cards[0]
        actual_card = deck[card_index]
        
        logger.info(f"   ✅ Выбрана карта: {actual_card['display']} (индекс {card_index})")
        
        # --- 8. СОХРАНЯЕМ ВЫБОР ---
        if used_slots_key not in active_duel:
            active_duel[used_slots_key] = []
        
        active_duel[slots_key].append({
            "card": actual_card,
            "sticker_file_id": sticker.file_id,
            "sticker_set": sticker.set_name,
            "position": card_index,
            "sticker_emoji": sticker_emoji,
            "card_type": card_type
        })
        
        active_duel[used_slots_key].append(card_index)
        
        # --- 9. УДАЛЯЕМ СТИКЕР ИЗ ЧАТА ---
        await message.delete()
        
        # --- 10. ОБНОВЛЯЕМ СТАТУС (РЕДАКТИРУЕМ) ---
        await update_status(duel_id)
        
        # --- 11. ПРОВЕРЯЕМ, ЗАКОНЧИЛ ЛИ ИГРОК 3 ХОДА ---
        if len(active_duel[slots_key]) == 3:
            if active_duel["phase"] == "player1_turn":
                player_name = (await bot.get_chat(active_duel["player1"])).first_name
                next_player_id = active_duel["player2"]
                next_player_name = (await bot.get_chat(next_player_id)).first_name
                
                active_duel["phase"] = "player2_turn"
                
                # Редактируем статусное сообщение вместо отправки нового
                await handle_turn_complete(duel_id, chat_id, player_name, next_player_name)
                
                # Обновляем статус для следующего игрока
                await update_status(duel_id)
                
            else:
                # Редактируем статусное сообщение
                if active_duel.get("status_message_id"):
                    try:
                        await bot.edit_message_text(
                            "✅ <b>Оба игрока сделали по 3 хода!</b>\n\n"
                            "🔄 Вскрываем карты...",
                            chat_id=chat_id,
                            message_id=active_duel["status_message_id"],
                            parse_mode=ParseMode.HTML
                        )
                    except:
                        pass
                
                await reveal_duel(duel_id)
        else:
            moves_left = 3 - len(active_duel[slots_key])
            # Редактируем статусное сообщение с информацией об остатке ходов
            await edit_status_message(chat_id, active_duel.get("status_message_id"),
                f"✅ Ход зафиксирован! Осталось ходов: {moves_left}")
            
    except Exception as e:
        logger.error(f"❌ Ошибка обработки стикера: {e}")
        import traceback
        logger.error(traceback.format_exc())
        await message.answer(f"❌ Ошибка: {str(e)}")

async def edit_status_message(chat_id: int, message_id: int, text: str):
    """Вспомогательная функция для редактирования статусного сообщения"""
    if not message_id:
        return
    try:
        await bot.edit_message_text(
            text,
            chat_id=chat_id,
            message_id=message_id,
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.warning(f"⚠️ Не удалось отредактировать сообщение: {e}")
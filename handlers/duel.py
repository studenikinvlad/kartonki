import time
import asyncio
import random
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ParseMode
from aiogram import Router
from .common import (
    active_duels,
    waiting_players,
    bot,
    sticker_mgr,
    logger,
    generate_deck,
    get_card_type,
    get_card_display,
    get_winner,
    get_card_emoji,  # ← ДОБАВЛЯЕМ ИМПОРТ
    duel_timeout_tasks,
)
from database import update_player_stats, get_last_duel_number

router = Router()

DUEL_TIMEOUT = 120  # 2 минуты на принятие
TURN_TIMEOUT = 180  # 3 минуты на ход

async def auto_cancel_duel(duel_id: str, timeout: int = DUEL_TIMEOUT):
    """Автоматически отменяет дуэль по таймауту"""
    await asyncio.sleep(timeout)
    
    if duel_id in active_duels:
        session = active_duels[duel_id]
        if session.get("phase") == "waiting":
            logger.info(f"⏰ Дуэль {duel_id} отменена по таймауту")
            
            try:
                await bot.send_message(
                    session["chat_id"],
                    "⏰ <b>Дуэль отменена</b>\n\n"
                    "Соперник не принял вызов вовремя.",
                    parse_mode=ParseMode.HTML
                )
            except:
                pass
            
            # Удаляем сообщение с приглашением
            if session.get("message_id"):
                try:
                    await bot.delete_message(session["chat_id"], session["message_id"])
                except:
                    pass
            
            del active_duels[duel_id]
            if duel_id in duel_timeout_tasks:
                del duel_timeout_tasks[duel_id]

async def auto_turn_timeout(duel_id: str):
    """Автоматически пропускает ход по таймауту"""
    await asyncio.sleep(TURN_TIMEOUT)
    
    if duel_id not in active_duels:
        return
    
    session = active_duels[duel_id]
    if session["phase"] not in ["player1_turn", "player2_turn"]:
        return
    
    logger.info(f"⏰ Таймаут хода в дуэли {duel_id}")
    
    try:
        # Определяем, чей ход
        if session["phase"] == "player1_turn":
            current_player = session["player1"]
            other_player = session["player2"]
        else:
            current_player = session["player2"]
            other_player = session["player1"]
        
        # Автоматически заполняем случайными картами
        deck_key = "p1_deck" if session["phase"] == "player1_turn" else "p2_deck"
        slots_key = "p1_slots" if session["phase"] == "player1_turn" else "p2_slots"
        used_key = "p1_used_positions" if session["phase"] == "player1_turn" else "p2_used_positions"
        
        deck = session[deck_key]
        used = session.get(used_key, [])
        
        # Заполняем до 3 карт
        while len(session[slots_key]) < 3:
            available = [i for i in range(len(deck)) if i not in used]
            if not available:
                break
            idx = random.choice(available)
            card = deck[idx]
            session[slots_key].append({
                "card": card,
                "sticker_file_id": f"auto_{idx}",
                "sticker_set": session.get("p1_set" if "p1" in slots_key else "p2_set"),
                "position": idx,
                "sticker_emoji": get_card_emoji(card["type"]),  # ← ТЕПЕРЬ РАБОТАЕТ
                "card_type": card["type"]
            })
            used.append(idx)
        
        session[used_key] = used
        
        # Переключаем ход
        if session["phase"] == "player1_turn":
            session["phase"] = "player2_turn"
            await bot.send_message(
                session["chat_id"],
                f"⏰ Ход пропущен по таймауту!\n"
                f"🎯 Теперь ход другого игрока.",
                parse_mode=ParseMode.HTML
            )
            from .duel import update_status
            await update_status(duel_id)
        else:
            await bot.send_message(
                session["chat_id"],
                "⏰ Оба игрока сделали ходы по таймауту! Вскрываем карты...",
                parse_mode=ParseMode.HTML
            )
            from .duel import reveal_duel
            await reveal_duel(duel_id)
            
    except Exception as e:
        logger.error(f"❌ Ошибка при таймауте хода: {e}")
        import traceback
        logger.error(traceback.format_exc())

async def create_duel_invite(
    message: Message, 
    player1_id: int, 
    player2_id: int, 
    auto_start: bool = False
):
    logger.info(f"📝 Создание приглашения: {player1_id} vs {player2_id}")
    
    try:
        player1 = await bot.get_chat(player1_id)
        player2 = await bot.get_chat(player2_id)
        
        # Получаем номер следующей дуэли
        duel_number = get_last_duel_number() + 1
        
        duel_id = f"duel_{duel_number}_{int(time.time())}"
        
        active_duels[duel_id] = {
            "duel_number": duel_number,  # ← добавляем номер
            "player1": player1_id,
            "player2": player2_id,
            "p1_deck": None,
            "p2_deck": None,
            "p1_set": None,
            "p2_set": None,
            "p1_slots": [],
            "p2_slots": [],
            "p1_used_positions": [],
            "p2_used_positions": [],
            "phase": "waiting",
            "chat_id": message.chat.id,
            "message_id": None,
            "status_message_id": None,
            "created_at": time.time()
        }
        
        if auto_start:
            await create_duel_packs(duel_id, message)
        else:
            # Запускаем таймер на отмену
            task = asyncio.create_task(auto_cancel_duel(duel_id))
            duel_timeout_tasks[duel_id] = task
            
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="✅ Принять", 
                            callback_data=f"accept_{duel_id}"
                        ),
                        InlineKeyboardButton(
                            text="❌ Отказаться", 
                            callback_data=f"reject_{duel_id}"
                        )
                    ]
                ]
            )
            
            invite_text = (
                f"⚔️ <b>Вызов на дуэль #{duel_number}!</b>\n\n"  # ← показываем номер
                f"{player1.first_name} вызывает {player2.first_name}!\n\n"
                f"⏰ У вас есть {DUEL_TIMEOUT} секунд, чтобы принять!"
            )
            
            sent_msg = await message.answer(
                invite_text, 
                reply_markup=keyboard, 
                parse_mode=ParseMode.HTML
            )
            
            active_duels[duel_id]["message_id"] = sent_msg.message_id
            
    except Exception as e:
        logger.error(f"❌ Ошибка: {e}")

async def create_duel_packs(duel_id: str, message: Message):
    session = active_duels.get(duel_id)
    if not session:
        return
    
    # Отменяем таймаут на принятие
    if duel_id in duel_timeout_tasks:
        duel_timeout_tasks[duel_id].cancel()
        del duel_timeout_tasks[duel_id]
    
    try:
        p1 = await bot.get_chat(session["player1"])
        p2 = await bot.get_chat(session["player2"])
        
        p1_deck = generate_deck()
        p2_deck = generate_deck()
        
        p1_set_name = await sticker_mgr.create_duel_pack(session["player1"], p1_deck)
        p2_set_name = await sticker_mgr.create_duel_pack(session["player2"], p2_deck)
        
        session["p1_deck"] = p1_deck
        session["p2_deck"] = p2_deck
        session["p1_set"] = p1_set_name
        session["p2_set"] = p2_set_name
        
        # Упрощенное сообщение о создании стикерпаков
        await bot.send_message(
            session["chat_id"],
            f"📌 <b>Стикерпаки созданы!</b>\n\n"
            f"🔹 <a href='https://t.me/addstickers/{p1_set_name}'>Стикерпак {p1.first_name}</a>\n"
            f"🔹 <a href='https://t.me/addstickers/{p2_set_name}'>Стикерпак {p2.first_name}</a>\n\n"
            f"⚔️ <b>Дуэль начинается!</b>\n"
            f"📌 <b>Сначала ходит {p1.first_name}</b>",
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True
        )
        
        # Запускаем таймаут на ходы
        asyncio.create_task(auto_turn_timeout(duel_id))
        
        await start_duel(duel_id, message)
        
    except Exception as e:
        logger.error(f"❌ Ошибка создания стикерпаков: {e}")
        import traceback
        logger.error(traceback.format_exc())
        await bot.send_message(
            session["chat_id"],
            f"❌ Ошибка создания стикерпаков: {str(e)}"
        )

async def start_duel(duel_id: str, message: Message):
    logger.info(f"⚔️ СТАРТ ДУЭЛИ: {duel_id}")
    
    session = active_duels.get(duel_id)
    if not session:
        return
    
    try:
        p1 = await bot.get_chat(session["player1"])
        
        status_msg = await bot.send_message(
            session["chat_id"],
            f"🎯 <b>Ход {p1.first_name}</b>\n\n"
            f"Отправьте 3 заглушки 🃏\n"
            f"Прогресс: 0/3\n"
            f"⏰ У вас {TURN_TIMEOUT} секунд на ход!\n"
            f"\n<i>⏳ Ожидание хода...</i>",
            parse_mode=ParseMode.HTML
        )
        
        session["status_message_id"] = status_msg.message_id
        session["phase"] = "player1_turn"
        
        logger.info(f"   ✅ Дуэль запущена, ходит {p1.first_name}")
        
    except Exception as e:
        logger.error(f"❌ Ошибка старта: {e}")

async def update_status(duel_id: str):
    """Обновляет сообщение со статусом хода (редактирует, а не отправляет новое)"""
    session = active_duels.get(duel_id)
    if not session or not session.get("status_message_id"):
        return
    
    try:
        p1 = await bot.get_chat(session["player1"])
        p2 = await bot.get_chat(session["player2"])
        
        p1_moves = len(session["p1_slots"])
        p2_moves = len(session["p2_slots"])
        
        # Определяем, кто сейчас ходит
        if session["phase"] == "player1_turn":
            current_player = p1.first_name
            current_id = session["player1"]
            moves = p1_moves
            player_emoji = "🔵"
        else:
            current_player = p2.first_name
            current_id = session["player2"]
            moves = p2_moves
            player_emoji = "🔴"
        
        # Анимированное троеточие
        dots = ["⏳", "⏳⏳", "⏳⏳⏳"]
        dot_index = moves % 3
        loading = dots[dot_index]
        
        # Прогресс-бар
        progress_bar = "▰" * moves + "▱" * (3 - moves)
        
        # Формируем текст статуса (без показа карт)
        text = (
            f"{player_emoji} <b>Ход {current_player}</b>\n\n"
            f"Отправьте заглушку 🃏\n"
            f"Прогресс: {moves}/3 {progress_bar}\n\n"
            f"<i>{loading} Ожидание хода...</i>"
        )
        
        await bot.edit_message_text(
            text,
            chat_id=session["chat_id"],
            message_id=session["status_message_id"],
            parse_mode=ParseMode.HTML
        )
        
    except Exception as e:
        logger.warning(f"⚠️ Не удалось обновить статус: {e}")


async def reveal_duel(duel_id: str):
    session = active_duels.get(duel_id)
    if not session:
        return
    
    try:
        p1 = await bot.get_chat(session["player1"])
        p2 = await bot.get_chat(session["player2"])
        
        p1_slots = session["p1_slots"]
        p2_slots = session["p2_slots"]
        
        p1_wins = 0
        p2_wins = 0

        duel_number = session.get("duel_number", 0)
        
        text = "⚔️ <b>РЕЗУЛЬТАТЫ ДУЭЛИ</b>\n"
        text += "═" * 30 + "\n\n"
        text += f"👤 {p1.first_name} vs 👤 {p2.first_name}\n\n"
        
        text += "═" * 30 + "\n"
        text += "⚔️ <b>БИТВА КАРТ</b>\n\n"
        
        for round_num in range(3):
            p1_card = p1_slots[round_num]["card"]
            p2_card = p2_slots[round_num]["card"]
            
            p1_type = get_card_type(p1_card)
            p2_type = get_card_type(p2_card)
            
            p1_display = get_card_display(p1_card)
            p2_display = get_card_display(p2_card)
            
            winner = get_winner(p1_type, p2_type)
            
            if winner == 0:
                winner_text = "🤝 Ничья"
            elif winner == 1:
                winner_text = f"🏆 {p1.first_name}"
                p1_wins += 1
            else:
                winner_text = f"🏆 {p2.first_name}"
                p2_wins += 1
            
            text += (
                f"<b>Раунд {round_num + 1}:</b>\n"
                f"  {p1.first_name}: {p1_display}\n"
                f"  {p2.first_name}: {p2_display}\n"
                f"  → {winner_text}\n\n"
            )
        
        text += "═" * 30 + "\n"
        text += f"\n📊 <b>Счет:</b> {p1_wins} : {p2_wins}\n"
        
        if p1_wins > p2_wins:
            text += f"\n🏆 <b>ПОБЕДИТЕЛЬ: {p1.first_name}</b> 🎉"
            winner_id = session["player1"]
        elif p2_wins > p1_wins:
            text += f"\n🏆 <b>ПОБЕДИТЕЛЬ: {p2.first_name}</b> 🎉"
            winner_id = session["player2"]
        else:
            text += "\n🤝 <b>НИЧЬЯ!</b>"
            winner_id = None
        
        await bot.send_message(
            session["chat_id"],
            text,
            parse_mode=ParseMode.HTML
        )
        
        # Удаляем сообщение со статусом
        if session.get("status_message_id"):
            try:
                await bot.delete_message(session["chat_id"], session["status_message_id"])
            except:
                pass
        
        # Обновляем статистику в БД
        if winner_id is None:
            update_player_stats(session["player1"], "draw")
            update_player_stats(session["player2"], "draw")
        else:
            loser_id = session["player2"] if winner_id == session["player1"] else session["player1"]
            update_player_stats(winner_id, "win")
            update_player_stats(loser_id, "loss")
        
        # Сохраняем дуэль в БД
        from database import save_duel
        save_duel(
            duel_id=duel_id,
            duel_number=duel_number,
            player1_id=session["player1"],
            player2_id=session["player2"],
            winner_id=winner_id,
            player1_cards=session["p1_deck"],
            player2_cards=session["p2_deck"],
            player1_slots=session["p1_slots"],
            player2_slots=session["p2_slots"],
            score=f"{p1_wins}:{p2_wins}",
            chat_id=session["chat_id"]
        )
        
        # Удаляем стикерпаки дуэли
        try:
            if session.get("p1_set"):
                await sticker_mgr.delete_pack(session["p1_set"])
            if session.get("p2_set"):
                await sticker_mgr.delete_pack(session["p2_set"])
            logger.info(f"✅ Стикерпаки дуэли {duel_id} удалены")
        except Exception as e:
            logger.warning(f"⚠️ Не удалось удалить стикерпаки: {e}")
        
        # Удаляем дуэль из активных
        if duel_id in active_duels:
            del active_duels[duel_id]
        
        logger.info(f"✅ Дуэль {duel_id} завершена")
        
    except Exception as e:
        logger.error(f"❌ Ошибка вскрытия: {e}")
        import traceback
        logger.error(traceback.format_exc())
        if duel_id in active_duels:
            del active_duels[duel_id]
    session = active_duels.get(duel_id)
    if not session:
        return
    
    try:
        p1 = await bot.get_chat(session["player1"])
        p2 = await bot.get_chat(session["player2"])
        
        p1_slots = session["p1_slots"]
        p2_slots = session["p2_slots"]
        
        p1_wins = 0
        p2_wins = 0
        
        text = "⚔️ <b>РЕЗУЛЬТАТЫ ДУЭЛИ</b>\n"
        text += "═" * 30 + "\n\n"
        text += f"👤 {p1.first_name} vs 👤 {p2.first_name}\n\n"
        
        text += "📊 <b>Все карты игроков:</b>\n\n"
        
        text += f"<b>{p1.first_name}:</b>\n"
        for i, card in enumerate(session["p1_deck"], 1):
            card_display = get_card_display(card)
            is_selected = any(slot["card"]["name"] == card["name"] for slot in p1_slots)
            marker = "✅" if is_selected else "⬜"
            text += f"  {marker} {card_display}\n"
        
        text += f"\n<b>{p2.first_name}:</b>\n"
        for i, card in enumerate(session["p2_deck"], 1):
            card_display = get_card_display(card)
            is_selected = any(slot["card"]["name"] == card["name"] for slot in p2_slots)
            marker = "✅" if is_selected else "⬜"
            text += f"  {marker} {card_display}\n"
        
        text += "\n" + "═" * 30 + "\n"
        text += "⚔️ <b>БИТВА КАРТ</b>\n\n"
        
        for round_num in range(3):
            p1_card = p1_slots[round_num]["card"]
            p2_card = p2_slots[round_num]["card"]
            
            p1_type = get_card_type(p1_card)
            p2_type = get_card_type(p2_card)
            
            p1_display = get_card_display(p1_card)
            p2_display = get_card_display(p2_card)
            
            winner = get_winner(p1_type, p2_type)
            
            if winner == 0:
                winner_text = "🤝 Ничья"
            elif winner == 1:
                winner_text = f"🏆 {p1.first_name}"
                p1_wins += 1
            else:
                winner_text = f"🏆 {p2.first_name}"
                p2_wins += 1
            
            text += (
                f"<b>Раунд {round_num + 1}:</b>\n"
                f"  {p1.first_name}: {p1_display}\n"
                f"  {p2.first_name}: {p2_display}\n"
                f"  → {winner_text}\n\n"
            )
        
        text += "═" * 30 + "\n"
        text += f"\n📊 <b>Счет:</b> {p1_wins} : {p2_wins}\n"
        
        if p1_wins > p2_wins:
            text += f"\n🏆 <b>ПОБЕДИТЕЛЬ: {p1.first_name}</b> 🎉"
            winner_id = session["player1"]
        elif p2_wins > p1_wins:
            text += f"\n🏆 <b>ПОБЕДИТЕЛЬ: {p2.first_name}</b> 🎉"
            winner_id = session["player2"]
        else:
            text += "\n🤝 <b>НИЧЬЯ!</b>"
            winner_id = None
        
        await bot.send_message(
            session["chat_id"],
            text,
            parse_mode=ParseMode.HTML
        )
        
        # Удаляем сообщение со статусом
        if session.get("status_message_id"):
            try:
                await bot.delete_message(session["chat_id"], session["status_message_id"])
            except:
                pass
        
        # Обновляем статистику в БД
        if winner_id is None:
            update_player_stats(session["player1"], "draw")
            update_player_stats(session["player2"], "draw")
        else:
            loser_id = session["player2"] if winner_id == session["player1"] else session["player1"]
            update_player_stats(winner_id, "win")
            update_player_stats(loser_id, "loss")
        
        # Сохраняем дуэль в БД
        from database import save_duel  # ← ИСПРАВЛЕНО
        save_duel(
            duel_id=duel_id,
            player1_id=session["player1"],
            player2_id=session["player2"],
            winner_id=winner_id,
            player1_cards=session["p1_deck"],
            player2_cards=session["p2_deck"],
            player1_slots=session["p1_slots"],
            player2_slots=session["p2_slots"],
            score=f"{p1_wins}:{p2_wins}",
            chat_id=session["chat_id"]
        )
        
        # Удаляем стикерпаки дуэли
        try:
            if session.get("p1_set"):
                await sticker_mgr.delete_pack(session["p1_set"])
            if session.get("p2_set"):
                await sticker_mgr.delete_pack(session["p2_set"])
            logger.info(f"✅ Стикерпаки дуэли {duel_id} удалены")
        except Exception as e:
            logger.warning(f"⚠️ Не удалось удалить стикерпаки: {e}")
        
        # Удаляем дуэль из активных
        if duel_id in active_duels:
            del active_duels[duel_id]
        
        logger.info(f"✅ Дуэль {duel_id} завершена")
        
    except Exception as e:
        logger.error(f"❌ Ошибка вскрытия: {e}")
        import traceback
        logger.error(traceback.format_exc())
        if duel_id in active_duels:
            del active_duels[duel_id]
"""Команды бота."""

import re
import time
from aiogram import F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram import Router
from .common import (
    active_duels, 
    waiting_players, 
    bot,  
    sticker_mgr, 
    logger,
    ALL_CARDS
)
from .duel import create_duel_invite
from database import get_top_players, get_player_stats, get_total_players, get_duel_stats

router = Router()

# ============ ОСНОВНЫЕ КОМАНДЫ ============

@router.message(Command("start"))
async def cmd_start(message: Message):
    is_group = message.chat.type in ["group", "supergroup"]
    
    if is_group:
        await message.answer(
            "🎴 <b>Дуэль на стикерах!</b>\n\n"
            "Как вызвать на дуэль:\n"
            "1️⃣ Ответьте на сообщение игрока → /duel\n"
            "2️⃣ Напишите /duel @username\n"
            "3️⃣ Напишите просто /duel для случайного поиска\n\n"
            "📌 <b>Правила игры:</b>\n"
            "🗿 Камень > ✂️ Ножницы\n"
            "✂️ Ножницы > 📄 Бумага\n"
            "📄 Бумага > 🗿 Камень\n\n"
            "🎯 <b>Как это работает:</b>\n"
            "• Из 9 карт выбираются 5 случайных\n"
            "• Вы видите свои карты и знаете, какая заглушка чему соответствует\n"
            "• Сначала ходит Игрок 1 (3 хода), потом Игрок 2 (3 хода)\n"
            "• Выбирайте заглушки осознанно!\n\n"
            "⚠️ <b>Важно:</b> Используйте только заглушки 🃏 из первого ряда!\n"
            "Команды: /top, /cancel, /whoami, /profile",
            parse_mode=ParseMode.HTML
        )
    else:
        await message.answer(
            "🎴 <b>Добро пожаловать!</b>\n\n"
            "Добавьте меня в группу для дуэлей!\n"
            "Команды: /duel, /top, /whoami, /profile",
            parse_mode=ParseMode.HTML
        )


@router.message(Command("whoami"))
async def cmd_whoami(message: Message):
    user = message.from_user
    chat = message.chat
    
    text = (
        f"👤 <b>Информация о вас:</b>\n\n"
        f"ID: <code>{user.id}</code>\n"
        f"Имя: {user.first_name}\n"
        f"Username: @{user.username if user.username else 'Нет'}\n"
        f"Бот: {'Да' if user.is_bot else 'Нет'}\n\n"
        f"📊 <b>Информация о чате:</b>\n"
        f"ID: <code>{chat.id}</code>\n"
        f"Тип: {chat.type}"
    )
    await message.answer(text, parse_mode=ParseMode.HTML)


@router.message(Command("top"))
async def cmd_top(message: Message):
    top_players = get_top_players(10)
    total_players = get_total_players()
    duel_stats = get_duel_stats()
    
    if not top_players:
        await message.answer(
            "📊 <b>Статистика пока пуста!</b>\n\n"
            "Сыграйте несколько дуэлей!",
            parse_mode=ParseMode.HTML
        )
        return
    
    text = "🏆 <b>Топ игроков</b>\n"
    text += f"👥 Всего игроков: {total_players}\n"
    text += f"⚔️ Всего дуэлей: {duel_stats['total']}\n"
    text += "═" * 20 + "\n\n"
    
    medals = ["🥇", "🥈", "🥉"]
    
    for i, player in enumerate(top_players, 1):
        medal = medals[i-1] if i <= 3 else f"{i}."
        
        name = player['first_name'] or f"Игрок {player['user_id']}"
        if player['username']:
            name = f"@{player['username']}"
        
        total = player['wins'] + player['losses'] + player['draws']
        win_rate = (player['wins'] / total * 100) if total > 0 else 0
        
        text += (
            f"{medal} <b>{name}</b>\n"
            f"   🏆 {player['wins']} побед\n"
            f"   💔 {player['losses']} поражений\n"
            f"   🤝 {player['draws']} ничьих\n"
            f"   📊 {win_rate:.1f}% побед\n"
            f"   🎯 {total} игр\n\n"
        )
    
    await message.answer(text, parse_mode=ParseMode.HTML)


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    """Показывает статистику конкретного игрока"""
    user_id = message.from_user.id
    user = await bot.get_chat(user_id)
    
    stats = get_player_stats(user_id)
    
    if not stats or stats['total_games'] == 0:
        await message.answer(
            f"📊 <b>Статистика {user.first_name}</b>\n\n"
            "Вы еще не сыграли ни одной дуэли!",
            parse_mode=ParseMode.HTML
        )
        return
    
    total = stats['wins'] + stats['losses'] + stats['draws']
    win_rate = (stats['wins'] / total * 100) if total > 0 else 0
    
    text = (
        f"📊 <b>Статистика {user.first_name}</b>\n\n"
        f"🏆 Побед: {stats['wins']}\n"
        f"💔 Поражений: {stats['losses']}\n"
        f"🤝 Ничьих: {stats['draws']}\n"
        f"🎯 Всего игр: {stats['total_games']}\n"
        f"📊 Процент побед: {win_rate:.1f}%\n"
    )
    
    await message.answer(text, parse_mode=ParseMode.HTML)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message):
    user_id = message.from_user.id
    
    if user_id in waiting_players:
        del waiting_players[user_id]
        await message.answer("✅ Поиск соперника отменен!")
        return
    
    for duel_id, session in list(active_duels.items()):
        if user_id in [session["player1"], session["player2"]]:
            if session.get("p1_set"):
                try:
                    await sticker_mgr.delete_pack(session["p1_set"])
                except:
                    pass
            if session.get("p2_set"):
                try:
                    await sticker_mgr.delete_pack(session["p2_set"])
                except:
                    pass
            del active_duels[duel_id]
            await message.answer("✅ Дуэль отменена!")
            return
    
    await message.answer("❌ Вы не участвуете ни в какой дуэли")


# ============ ПРОФИЛЬ ============

async def get_profile_text(user_id: int) -> tuple:
    """Возвращает текст профиля и клавиатуру"""
    user = await bot.get_chat(user_id)
    stats = get_player_stats(user_id)
    
    if not stats:
        return None, None
    
    total = stats['wins'] + stats['losses'] + stats['draws']
    win_rate = (stats['wins'] / total * 100) if total > 0 else 0
    
    total_players = get_total_players()
    duel_stats = get_duel_stats()
    
    text = (
        f"👤 <b>Профиль игрока</b>\n"
        f"{'═' * 30}\n\n"
        f"<b>{user.first_name}</b>"
        f"{' (@' + user.username + ')' if user.username else ''}\n\n"
        f"📊 <b>Личная статистика</b>\n"
        f"  🏆 Побед: <b>{stats['wins']}</b>\n"
        f"  💔 Поражений: <b>{stats['losses']}</b>\n"
        f"  🤝 Ничьих: <b>{stats['draws']}</b>\n"
        f"  📈 Всего игр: <b>{total}</b>\n"
        f"  🎯 Процент побед: <b>{win_rate:.1f}%</b>\n\n"
        f"🌍 <b>Общая статистика</b>\n"
        f"  👥 Всего игроков: <b>{total_players}</b>\n"
        f"  ⚔️ Всего дуэлей: <b>{duel_stats['total']}</b>\n"
        f"  🏆 Побед Игрока 1: <b>{duel_stats['player1_wins']}</b>\n"
        f"  🏆 Побед Игрока 2: <b>{duel_stats['player2_wins']}</b>\n"
        f"  🤝 Ничьих: <b>{duel_stats['draws']}</b>\n\n"
        f"📅 В игре с: <code>{stats['created_at'][:10]}</code>"
    )
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎴 Моя коллекция", callback_data="view_collection")
            ],
            [
                InlineKeyboardButton(text="📊 Детальная статистика", callback_data="view_stats"),
                InlineKeyboardButton(text="🔄 Обновить", callback_data="refresh_profile")
            ]
        ]
    )
    
    return text, keyboard


@router.message(Command("profile"))
async def cmd_profile(message: Message):
    """Полный профиль игрока со статистикой и коллекцией"""
    user_id = message.from_user.id
    
    text, keyboard = await get_profile_text(user_id)
    
    if not text:
        await message.answer(
            "❌ <b>Профиль не найден!</b>\n\n"
            "Сыграйте хотя бы одну дуэль, чтобы создать профиль.",
            parse_mode=ParseMode.HTML
        )
        return
    
    await message.answer(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


# ============ КОЛБЭКИ ДЛЯ ПРОФИЛЯ ============

@router.callback_query(F.data == "view_stats")
async def callback_view_stats(callback: CallbackQuery):
    """Детальная статистика игрока"""
    user_id = callback.from_user.id
    user = await bot.get_chat(user_id)
    stats = get_player_stats(user_id)
    
    if not stats:
        await callback.answer("❌ Статистика не найдена", show_alert=True)
        # Возвращаемся в профиль
        text, keyboard = await get_profile_text(user_id)
        if text:
            await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
        return
    
    total = stats['wins'] + stats['losses'] + stats['draws']
    win_rate = (stats['wins'] / total * 100) if total > 0 else 0
    
    text = (
        f"📊 <b>Детальная статистика</b>\n"
        f"{'═' * 30}\n\n"
        f"👤 <b>{user.first_name}</b>\n\n"
        f"🏆 <b>Побед:</b> {stats['wins']}\n"
        f"💔 <b>Поражений:</b> {stats['losses']}\n"
        f"🤝 <b>Ничьих:</b> {stats['draws']}\n"
        f"📈 <b>Всего игр:</b> {total}\n"
        f"🎯 <b>Процент побед:</b> {win_rate:.1f}%\n"
        f"📊 <b>Соотношение:</b> {stats['wins']}:{stats['losses']}\n\n"
        f"📅 <b>Дата регистрации:</b> {stats['created_at'][:16]}\n"
        f"🔄 <b>Последнее обновление:</b> {stats['updated_at'][:16]}"
    )
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад в профиль", callback_data="back_to_profile")]
        ]
    )
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    await callback.answer()


@router.callback_query(F.data == "refresh_profile")
async def callback_refresh_profile(callback: CallbackQuery):
    """Обновляет профиль"""
    await callback.answer("🔄 Обновляем...")
    user_id = callback.from_user.id
    
    text, keyboard = await get_profile_text(user_id)
    
    if not text:
        await callback.message.edit_text(
            "❌ <b>Профиль не найден!</b>\n\n"
            "Сыграйте хотя бы одну дуэль, чтобы создать профиль.",
            parse_mode=ParseMode.HTML
        )
        await callback.answer("❌ Профиль не найден", show_alert=True)
        return
    
    try:
        # Пробуем отредактировать существующее сообщение
        await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
        await callback.answer("✅ Профиль обновлен!")
    except Exception as e:
        # Если не удалось отредактировать (сообщение удалено или изменилось)
        logger.warning(f"⚠️ Не удалось обновить сообщение: {e}")
        # Отправляем новое сообщение
        await callback.message.answer(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
        # Удаляем старое сообщение
        try:
            await callback.message.delete()
        except:
            pass
        await callback.answer("✅ Профиль обновлен (новое сообщение)")


@router.callback_query(F.data == "back_to_profile")
async def callback_back_to_profile(callback: CallbackQuery):
    """Возврат в профиль"""
    await callback.answer()
    user_id = callback.from_user.id
    
    text, keyboard = await get_profile_text(user_id)
    
    if not text:
        await callback.message.edit_text(
            "❌ <b>Профиль не найден!</b>\n\n"
            "Сыграйте хотя бы одну дуэль, чтобы создать профиль.",
            parse_mode=ParseMode.HTML
        )
        return
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


# ============ КОЛЛЕКЦИЯ ============

@router.callback_query(F.data == "view_collection")
async def callback_view_collection(callback: CallbackQuery):
    """Показывает коллекцию игрока"""
    from database import get_player_collection, get_player_collection_pack
    
    user_id = callback.from_user.id
    collection = get_player_collection(user_id)
    
    if not collection:
        await callback.answer("📭 Ваша коллекция пуста!", show_alert=True)
        return
    
    # Группируем по редкости
    grouped = {}
    for card in collection:
        rarity = card.get("rarity", "common")
        if rarity not in grouped:
            grouped[rarity] = []
        grouped[rarity].append(card)
    
    text = "🎴 <b>Ваша коллекция карт</b>\n"
    text += f"{'═' * 30}\n\n"
    
    rarity_order = ["legendary", "epic", "rare", "common"]
    rarity_emojis = {
        "legendary": "🌟",
        "epic": "🟪",
        "rare": "🟦",
        "common": "⬜"
    }
    rarity_names = {
        "legendary": "Легендарные",
        "epic": "Эпические",
        "rare": "Редкие",
        "common": "Обычные"
    }
    
    for rarity in rarity_order:
        if rarity not in grouped:
            continue
        
        cards = grouped[rarity]
        emoji = rarity_emojis.get(rarity, "⬜")
        name = rarity_names.get(rarity, rarity)
        
        text += f"{emoji} <b>{name}</b> ({len(cards)} шт.)\n"
        
        for card in cards[:15]:
            favorite = "⭐ " if card.get("is_favorite", False) else ""
            quantity = f" x{card['quantity']}" if card.get('quantity', 1) > 1 else ""
            text += f"  {favorite}{card['emoji']} {card['display_name']}{quantity}\n"
        
        if len(cards) > 15:
            text += f"  ... и еще {len(cards) - 15} карт\n"
        
        text += "\n"
    
    # Проверяем наличие стикерпака
    pack_name = get_player_collection_pack(user_id)
    
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Обновить стикерпак", callback_data="refresh_collection_pack")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад в профиль", callback_data="back_to_profile")
            ]
        ]
    )
    
    # Добавляем кнопку получения стикерпака если он есть
    if pack_name:
        keyboard.inline_keyboard.insert(0, [
            InlineKeyboardButton(text="📦 Получить стикерпак", callback_data="get_collection_pack")
        ])
        text += f"\n📦 <a href='https://t.me/addstickers/{pack_name}'>Стикерпак коллекции</a>"
    else:
        text += "\n⏳ Стикерпак еще не создан. Нажмите 'Обновить стикерпак' для создания."
    
    await callback.message.edit_text(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)
    await callback.answer()


@router.callback_query(F.data == "refresh_collection_pack")
async def callback_refresh_collection_pack(callback: CallbackQuery):
    """Обновляет стикерпак коллекции: удаляет старый и создает новый"""
    from database import get_player_collection, get_player_collection_pack, update_player_collection_pack
    
    user_id = callback.from_user.id
    
    await callback.answer("🔄 Обновляем стикерпак...", show_alert=False)
    
    # Получаем текущую коллекцию
    collection = get_player_collection(user_id)
    if not collection:
        await callback.answer("❌ Ваша коллекция пуста!", show_alert=True)
        return
    
    # Проверяем, есть ли старый стикерпак
    old_pack = get_player_collection_pack(user_id)
    if old_pack:
        # Удаляем старый стикерпак
        await sticker_mgr.delete_pack(old_pack)
        logger.info(f"🔄 Удален старый стикерпак {old_pack} для {user_id}")
    
    # Создаем карты для стикерпака
    cards = []
    for card in collection:
        cards.append({
            "type": card["card_type"],
            "name": card["name"],
            "display": card["display_name"],
            "emoji": card["emoji"]
        })
    
    # Создаем новый стикерпак
    pack_name = await sticker_mgr.create_collection_pack(user_id, cards)
    
    if pack_name:
        # Сохраняем в БД
        update_player_collection_pack(user_id, pack_name)
        logger.info(f"✅ Стикерпак коллекции обновлен для {user_id}: {pack_name}")
        
        # Обновляем сообщение с коллекцией (показываем обновленный стикерпак)
        await callback_view_collection(callback)
        await callback.answer("✅ Стикерпак обновлен!")
    else:
        await callback.answer("❌ Не удалось создать стикерпак", show_alert=True)
        logger.error(f"❌ Не удалось создать стикерпак для {user_id}")


@router.callback_query(F.data == "get_collection_pack")
async def callback_get_collection_pack(callback: CallbackQuery):
    """Отправляет ссылку на стикерпак коллекции"""
    from database import get_player_collection_pack
    
    user_id = callback.from_user.id
    pack_name = get_player_collection_pack(user_id)
    
    if not pack_name:
        await callback.answer("❌ Стикерпак еще не создан. Нажмите 'Обновить стикерпак'", show_alert=True)
        return
    
    # Просто показываем ссылку в сообщении, не отправляя новое
    await callback.message.answer(
        f"📦 <b>Ваш стикерпак коллекции</b>\n\n"
        f"<a href='https://t.me/addstickers/{pack_name}'>➕ Добавить стикерпак</a>\n\n"
        f"Или используйте команду:\n"
        f"<code>/addstickers {pack_name}</code>",
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True
    )
    await callback.answer()


# ============ ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ============

async def find_user_by_username(username: str, chat_id: int):
    try:
        chat = await bot.get_chat(f"@{username}")
        return chat
    except:
        pass
    
    try:
        admins = await bot.get_chat_administrators(chat_id)
        for admin in admins:
            if admin.user.username and admin.user.username.lower() == username.lower():
                return admin.user
    except:
        pass
    return None


async def find_user_by_username(username: str, chat_id: int):
    """Ищет пользователя по username в чате"""
    try:
        # Пробуем получить пользователя по username
        user = await bot.get_chat(f"@{username}")
        return user
    except:
        pass
    
    # Если не нашли, проверяем среди администраторов
    try:
        admins = await bot.get_chat_administrators(chat_id)
        for admin in admins:
            if admin.user.username and admin.user.username.lower() == username.lower():
                return admin.user
    except:
        pass
    return None


@router.message(Command("duel"))
async def cmd_duel(message: Message):
    logger.info("=" * 50)
    logger.info("📥 ПОЛУЧЕНА КОМАНДА /duel")
    logger.info(f"   От: {message.from_user.id}")
    logger.info(f"   Текст: {message.text}")
    
    user_id = message.from_user.id
    chat_id = message.chat.id
    is_group = message.chat.type in ["group", "supergroup"]
    
    if not is_group:
        await message.answer("❌ Работает только в группах!")
        return
    
    # Проверяем, не участвует ли уже игрок в дуэли
    for duel in active_duels.values():
        if user_id in [duel["player1"], duel["player2"]]:
            await message.answer("❌ Вы уже участвуете в дуэли!")
            return
    
    target_user = None
    bot_info = await bot.get_me()
    
    # Случай 1: Ответ на сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        
        if target_user.id == bot_info.id or target_user.is_bot:
            await message.answer("❌ Нельзя вызвать бота!")
            return
        
        if target_user.id == user_id:
            await message.answer("❌ Нельзя вызвать себя!")
            return
        
        await message.answer(f"🎯 Вызван: {target_user.first_name}")
    
    # Случай 2: Указан @username
    else:
        # Очищаем текст от упоминания бота
        clean_text = message.text
        if f"@{bot_info.username}" in clean_text:
            clean_text = clean_text.replace(f"/duel@{bot_info.username}", "")
            clean_text = clean_text.replace(f"@{bot_info.username}", "")
            clean_text = clean_text.strip()
        
        # Ищем username в очищенном тексте
        match = re.search(r'@(\w+)', clean_text)
        if match:
            target_username = match.group(1)
            
            # Проверяем, не пытается ли пользователь вызвать бота
            if target_username.lower() == bot_info.username.lower():
                await message.answer("❌ Нельзя вызвать бота!")
                return
            
            target_user = await find_user_by_username(target_username, chat_id)
            
            if not target_user:
                await message.answer(
                    f"❌ Пользователь @{target_username} не найден!\n\n"
                    f"💡 Ответьте на сообщение пользователя → /duel",
                    parse_mode=ParseMode.HTML
                )
                return
            
            if target_user.id == user_id:
                await message.answer("❌ Нельзя вызвать себя!")
                return
            
            await message.answer(f"🎯 Вызван: @{target_username}")
    
    # Случай 3: Случайный поиск (без указания соперника)
    if not target_user:
        # Проверяем, есть ли username в тексте (который мы не нашли)
        # и не является ли это ответом на сообщение
        has_username = False
        if message.text:
            # Проверяем наличие @username в исходном тексте (без учета бота)
            text_without_bot = message.text.replace(f"/duel@{bot_info.username}", "").replace(f"@{bot_info.username}", "").strip()
            if re.search(r'@(\w+)', text_without_bot):
                has_username = True
        
        # Если есть username, но мы его не нашли - ошибка
        if has_username and not message.reply_to_message:
            await message.answer(
                "❌ Не удалось найти пользователя.\n\n"
                "💡 Ответьте на сообщение пользователя → /duel\n"
                "Или напишите /duel @username",
                parse_mode=ParseMode.HTML
            )
            return
        
        # Если нет username - случайный поиск
        if user_id in waiting_players:
            await message.answer("❌ Вы уже в очереди!")
            return
        
        waiting_players[user_id] = {
            "chat_id": chat_id,
            "user": message.from_user,
            "timestamp": time.time()
        }
        
        # Ищем соперника в очереди
        for other_id, other_data in list(waiting_players.items()):
            if other_id != user_id and other_data["chat_id"] == chat_id:
                del waiting_players[user_id]
                del waiting_players[other_id]
                
                try:
                    other_user = await bot.get_chat(other_id)
                    if other_user.id == bot_info.id or other_user.is_bot:
                        continue
                except:
                    continue
                
                await create_duel_invite(message, user_id, other_id, auto_start=True)
                return
        
        await message.answer(
            "⏳ <b>Ищем соперника...</b>\n"
            "Напишите /cancel для отмены",
            parse_mode=ParseMode.HTML
        )
        return
    
    # Если есть цель для вызова
    if target_user:
        if target_user.id == bot_info.id or target_user.is_bot:
            await message.answer("❌ Нельзя вызвать бота!")
            return
        
        if target_user.id == user_id:
            await message.answer("❌ Нельзя вызвать себя!")
            return
        
        await create_duel_invite(message, user_id, target_user.id)
    logger.info("=" * 50)
    logger.info("📥 ПОЛУЧЕНА КОМАНДА /duel")
    logger.info(f"   От: {message.from_user.id}")
    logger.info(f"   Текст: {message.text}")
    
    user_id = message.from_user.id
    chat_id = message.chat.id
    is_group = message.chat.type in ["group", "supergroup"]
    
    if not is_group:
        await message.answer("❌ Работает только в группах!")
        return
    
    # Проверяем, не участвует ли уже игрок в дуэли
    for duel in active_duels.values():
        if user_id in [duel["player1"], duel["player2"]]:
            await message.answer("❌ Вы уже участвуете в дуэли!")
            return
    
    target_user = None
    bot_info = await bot.get_me()
    
    # Случай 1: Ответ на сообщение
    if message.reply_to_message:
        target_user = message.reply_to_message.from_user
        
        if target_user.id == bot_info.id or target_user.is_bot:
            await message.answer("❌ Нельзя вызвать бота!")
            return
        
        if target_user.id == user_id:
            await message.answer("❌ Нельзя вызвать себя!")
            return
        
        await message.answer(f"🎯 Вызван: {target_user.first_name}")
    
    # Случай 2: Указан @username
    else:
        # Убираем упоминание бота из текста команды (если есть)
        # Например: "/duel@dqwfbot @whanyaaa" -> "@whanyaaa"
        clean_text = message.text
        if f"@{bot_info.username}" in clean_text:
            # Убираем упоминание бота
            clean_text = clean_text.replace(f"/duel@{bot_info.username}", "")
            clean_text = clean_text.replace(f"@{bot_info.username}", "")
            clean_text = clean_text.strip()
        
        # Ищем username в очищенном тексте
        match = re.search(r'@(\w+)', clean_text)
        if match:
            target_username = match.group(1)
            
            # Проверяем, не пытается ли пользователь вызвать бота
            if target_username.lower() == bot_info.username.lower():
                await message.answer("❌ Нельзя вызвать бота!")
                return
            
            target_user = await find_user_by_username(target_username, chat_id)
            
            if not target_user:
                await message.answer(
                    f"❌ Пользователь @{target_username} не найден!\n\n"
                    f"💡 Ответьте на сообщение пользователя → /duel",
                    parse_mode=ParseMode.HTML
                )
                return
            
            if target_user.id == user_id:
                await message.answer("❌ Нельзя вызвать себя!")
                return
            
            await message.answer(f"🎯 Вызван: @{target_username}")
    
    # Случай 3: Случайный поиск (без указания соперника)
    if not target_user:
        # Проверяем, может быть в тексте есть username который мы пропустили
        # Например, если пользователь ввел "/duel @whanyaaa" без упоминания бота
        if not message.reply_to_message and not re.search(r'@(\w+)', message.text):
            if user_id in waiting_players:
                await message.answer("❌ Вы уже в очереди!")
                return
            
            waiting_players[user_id] = {
                "chat_id": chat_id,
                "user": message.from_user,
                "timestamp": time.time()
            }
            
            # Ищем соперника в очереди
            for other_id, other_data in list(waiting_players.items()):
                if other_id != user_id and other_data["chat_id"] == chat_id:
                    del waiting_players[user_id]
                    del waiting_players[other_id]
                    
                    try:
                        other_user = await bot.get_chat(other_id)
                        if other_user.id == bot_info.id or other_user.is_bot:
                            continue
                    except:
                        continue
                    
                    await create_duel_invite(message, user_id, other_id, auto_start=True)
                    return
            
            await message.answer(
                "⏳ <b>Ищем соперника...</b>\n"
                "Напишите /cancel для отмены",
                parse_mode=ParseMode.HTML
            )
            return
        else:
            # Если в тексте есть username, но мы его не нашли (ошибка)
            await message.answer(
                "❌ Не удалось найти пользователя.\n\n"
                "💡 Ответьте на сообщение пользователя → /duel\n"
                "Или напишите /duel @username",
                parse_mode=ParseMode.HTML
            )
            return
    
    # Если есть цель для вызова
    if target_user:
        if target_user.id == bot_info.id or target_user.is_bot:
            await message.answer("❌ Нельзя вызвать бота!")
            return
        
        if target_user.id == user_id:
            await message.answer("❌ Нельзя вызвать себя!")
            return
        
        await create_duel_invite(message, user_id, target_user.id)
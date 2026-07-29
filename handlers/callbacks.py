"""Callback-хендлеры кнопок принятия и отказа от дуэли."""

from aiogram import F
from aiogram.types import CallbackQuery
from aiogram import Router
from .common import active_duels, logger, sticker_mgr
from .duel import create_duel_packs

router = Router()

@router.callback_query(F.data.startswith("accept_"))
async def callback_accept(callback: CallbackQuery):
    duel_id = callback.data.replace("accept_", "")
    logger.info(f"📥 Принятие дуэли {duel_id} от {callback.from_user.id}")
    
    session = active_duels.get(duel_id)
    if not session:
        await callback.answer("❌ Дуэль уже завершена!")
        return
    
    if callback.from_user.id != session["player2"]:
        await callback.answer("❌ Это не для вас!")
        return
    
    await callback.answer("✅ Дуэль принята!")
    await callback.message.delete()
    await create_duel_packs(duel_id, callback.message)

@router.callback_query(F.data.startswith("reject_"))
async def callback_reject(callback: CallbackQuery):
    duel_id = callback.data.replace("reject_", "")
    logger.info(f"📥 Отказ от дуэли {duel_id} от {callback.from_user.id}")
    
    session = active_duels.get(duel_id)
    if not session:
        await callback.answer("❌ Дуэль уже завершена!")
        return
    
    if callback.from_user.id != session["player2"]:
        await callback.answer("❌ Это не для вас!")
        return
    
    # Удаляем стикерпаки если они есть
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
    
    # Отменяем таймауты
    from .common import duel_timeout_tasks
    if duel_id in duel_timeout_tasks:
        duel_timeout_tasks[duel_id].cancel()
        del duel_timeout_tasks[duel_id]
    
    await callback.answer("❌ Отказ")
    await callback.message.delete()
    del active_duels[duel_id]
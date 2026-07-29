import asyncio
import logging
from aiogram import Dispatcher
from aiogram.types import BotCommand
from aiogram.enums import ParseMode
from core.bot import bot
from handlers import router
from handlers.middlewares import PlayerRegistrationMiddleware
from database import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

async def main():
    print("=" * 60)
    print("🎴 БОТ ДЛЯ ДУЭЛЕЙ НА СТИКЕРАХ")
    print("=" * 60)
    
    init_db()
    print("✅ База данных готова")
    
    dp = Dispatcher()
    
    # Автоматическая регистрация игрока
    dp.update.middleware(PlayerRegistrationMiddleware())
    
    # Подключаем все роутеры
    dp.include_router(router)
    
    await bot.set_my_commands([
        BotCommand(command="start", description="🔄 Перезапустить"),
        BotCommand(command="duel", description="⚔️ Вызвать на дуэль"),
        BotCommand(command="profile", description="👤 Личный кабинет"),
        BotCommand(command="top", description="🏆 Топ игроков"),
        BotCommand(command="cancel", description="❌ Отменить"),
        BotCommand(command="whoami", description="👤 Информация о вас"),
    ])
    
    print("✅ БОТ ЗАПУЩЕН!")
    print("📌 Команды:")
    print("   /duel @username - вызвать игрока")
    print("   /duel (ответ на сообщение) - вызвать игрока")
    print("   /duel - случайный поиск")
    print("   /profile - личный кабинет со статистикой")
    print("   /top - топ игроков")
    print("   /cancel - отменить дуэль")
    print("   /whoami - информация о вас")
    print("=" * 60)
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
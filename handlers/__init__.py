from aiogram import Router

from .commands import router as commands_router
from .callbacks import router as callbacks_router
from .sticker import router as sticker_router
from .text import router as text_router
from .duel import router as duel_router

router = Router()

print("🔵 INCLUDING ROUTERS...")
print(f"🔵 commands_router: {commands_router}")
print(f"🔵 callbacks_router: {callbacks_router}")
print(f"🔵 sticker_router: {sticker_router}")
print(f"🔵 text_router: {text_router}")
print(f"🔵 duel_router: {duel_router}")

router.include_router(commands_router)
router.include_router(callbacks_router)
router.include_router(sticker_router)
router.include_router(text_router)
router.include_router(duel_router)

print(f"✅ Загружено роутеров: {len(router.sub_routers)}")
print(f"🔵 Все роутеры: {router.sub_routers}")
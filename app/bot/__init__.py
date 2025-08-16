from aiogram import Dispatcher
from app.bot.handlers import common, admin, shop

def setup_dispatcher(bot):
    dp = Dispatcher()
    dp.include_router(common.router)
    dp.include_router(shop.router)
    dp.include_router(admin.router)
    return dp

from aiogram import Router, types
from aiogram.filters import Command
from app.config import get_settings

router = Router()
settings = get_settings()

@router.message(Command("start"))
async def start(m: types.Message):
    kb = types.ReplyKeyboardMarkup(
        resize_keyboard=True,
        keyboard=[
            [types.KeyboardButton(text="🛒 خرید پلن"), types.KeyboardButton(text="📦 سفارش‌های من")],
            [types.KeyboardButton(text="ℹ️ راهنما")]
        ]
    )
    await m.answer(
        f"👋 خوش اومدی به {settings.SHOP_TITLE}!\n\n"
        "برای خرید پلن از منو استفاده کن.\n"
        "— ادمین‌ها: /admin",
        reply_markup=kb
    )

@router.message(Command("help"))
async def help_cmd(m: types.Message):
    await m.answer("📖 راهنما:\n/start - شروع\n/help - راهنما\n/plans - فهرست پلن‌ها")

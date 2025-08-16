from aiogram import Router, types, F
from aiogram.filters import Command
from sqlalchemy import select
from app.db import get_db
from app.models import Plan, Order
from app.config import get_settings

router = Router()
settings = get_settings()

@router.message(Command("plans"))
async def list_plans(m: types.Message):
    async for session in get_db():
        res = await session.execute(select(Plan).where(Plan.is_active==True).order_by(Plan.id.desc()))
        plans = res.scalars().all()
    if not plans:
        return await m.answer("فعلاً پلنی در دسترس نیست.")
    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text=f"{p.name} — {p.price} {p.currency}", callback_data=f"buy:{p.id}")]
        for p in plans
    ])
    await m.answer("🛒 پلن‌های موجود:", reply_markup=kb)

@router.message(F.text == "🛒 خرید پلن")
async def buy_menu(m: types.Message):
    await list_plans(m)

@router.callback_query(F.data.startswith("buy:"))
async def buy_choose_method(cb: types.CallbackQuery):
    plan_id = int(cb.data.split(":",1)[1])
    async for session in get_db():
        plan = await session.get(Plan, plan_id)
    if not plan or not plan.is_active:
        return await cb.answer("پلن در دسترس نیست.", show_alert=True)
    methods = [
        types.InlineKeyboardButton(text="💳 زرین‌پال", callback_data=f"pay:zarinpal:{plan_id}"),
        types.InlineKeyboardButton(text="🪙 کریپتو", callback_data=f"pay:nowpay:{plan_id}"),
        types.InlineKeyboardButton(text="🏦 کارت‌به‌کارت", callback_data=f"pay:c2c:{plan_id}"),
    ]
    kb = types.InlineKeyboardMarkup(inline_keyboard=[[m] for m in methods])
    await cb.message.edit_text(f"پلن انتخابی: <b>{plan.name}</b> — <b>{plan.price} {plan.currency}</b>\nروش پرداخت را انتخاب کنید:", reply_markup=kb)
    await cb.answer()

@router.callback_query(F.data.startswith("pay:"))
async def pay_dispatch(cb: types.CallbackQuery):
    _, provider, plan_id = cb.data.split(":")
    plan_id = int(plan_id)
    async for session in get_db():
        plan = await session.get(Plan, plan_id)
        if not plan or not plan.is_active:
            return await cb.answer("پلن در دسترس نیست.", show_alert=True)
        order = Order(user_tg_id=cb.from_user.id, plan_id=plan_id, status="pending", provider=provider, amount=plan.price, currency=plan.currency)
        session.add(order); await session.flush(); order_id = order.id; await session.commit()

    if provider == "zarinpal":
        from app.payments.zarinpal import create_payment
        callback_url = f"{str(settings.BASE_URL).rstrip('/')}/payments/zarinpal/callback" if settings.BASE_URL else ""
        try:
            authority, pay_url = await create_payment(int(float(plan.price)), f"Order #{order_id} - {plan.name}", callback_url)
        except Exception as e:
            return await cb.answer(f"خطا در اتصال به زرین‌پال: {e}", show_alert=True)
        async for session in get_db():
            o = await session.get(Order, order_id); o.provider_ref = authority; await session.commit()
        await cb.message.edit_text(f"✅ سفارش #{order_id} ساخته شد.\nبرای پرداخت به درگاه برو:\n{pay_url}")
    elif provider == "nowpay":
        await cb.message.edit_text(f"✅ سفارش #{order_id} ساخته شد.\n(کریپتو) به زودی…")
    else:
        card = settings.C2C_CARD_NUMBER or "----"
        await cb.message.edit_text(
            f"✅ سفارش #{order_id} ساخته شد.\n"
            f"مبلغ: <b>{plan.price} {plan.currency}</b>\n"
            f"کارت مقصد: <b>{card}</b>\n"
            f"پس از واریز، رسید/4 رقم آخر کارت خود را برای ادمین ارسال کنید تا تایید شود.\n"
            f"کد سفارش: <code>{order_id}</code>"
        )
    await cb.answer()

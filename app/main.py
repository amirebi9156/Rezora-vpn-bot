from fastapi import FastAPI, HTTPException
from aiogram import Bot, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
import asyncio, logging, json, datetime

from app.config import get_settings
from app.bot import setup_dispatcher
from app.db import engine, Base, get_db
from app.models import Order, Payment
from app.payments.zarinpal import verify_payment
from sqlalchemy import select

log = logging.getLogger("webhook")
logging.basicConfig(level=logging.INFO)

settings = get_settings()
bot = Bot(settings.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = setup_dispatcher(bot)

app = FastAPI(title="Rezora VPN Bot v0.4")

async def _register_webhook():
    if not settings.BASE_URL:
        log.warning("BASE_URL not set. Webhook disabled; polling mode will be used.")
        return False
    url = f"{str(settings.BASE_URL).rstrip('/')}/webhook/{settings.WEBHOOK_SECRET}"
    for i in range(5):
        try:
            me = await bot.get_me()
            log.info("Bot @%s (id=%s) is alive; setting webhook to %s", me.username, me.id, url)
            ok = await bot.set_webhook(url=url, drop_pending_updates=False, allowed_updates=["message","callback_query"])
            log.info("set_webhook result: %s", ok)
            return ok
        except Exception as e:
            log.error("set_webhook attempt %s failed: %s", i+1, e)
            await asyncio.sleep(2 + i)

async def _start_polling():
    log.info("Starting polling mode...")
    await dp.start_polling(bot, allowed_updates=["message","callback_query"])

@app.on_event("startup")
async def _startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    ok = await _register_webhook()
    if not ok:
        asyncio.create_task(_start_polling())

@app.post(f"/webhook/{settings.WEBHOOK_SECRET}")
async def telegram_webhook(update: dict):
    await dp.feed_webhook_update(bot, types.Update(**update))
    return {"ok": True}

@app.get("/")
async def health():
    mode = "webhook" if settings.BASE_URL else "polling"
    return {"status": "ok", "version": "v0.4", "mode": mode}

@app.get("/webhook/register")
async def webhook_register():
    ok = await _register_webhook()
    if not ok:
        raise HTTPException(500, "Failed to set webhook")
    return {"ok": True}

@app.get("/webhook/info")
async def webhook_info():
    return (await bot.get_webhook_info()).model_dump()

@app.get("/bot/whoami")
async def whoami():
    me = await bot.get_me()
    return {"id": me.id, "username": me.username}

# ----- Zarinpal callback -----
@app.get("/payments/zarinpal/callback")
async def zp_callback(Authority: str | None = None, Status: str | None = None):
    if not Authority:
        raise HTTPException(400, "No Authority")
    async for session in get_db():
        stmt = select(Order).where(Order.provider == "zarinpal", Order.provider_ref == Authority)
        row = (await session.execute(stmt)).scalar_one_or_none()
        if row is None:
            raise HTTPException(404, "Order not found")
        order_id = row.id
        amount = int(float(row.amount))
        user_tg_id = row.user_tg_id
    if Status != "OK":
        await bot.send_message(user_tg_id, "❌ پرداخت ناموفق/لغو شد.")
        return {"ok": False}
    res = await verify_payment(amount, Authority)
    data = res.get("data") or {}
    if data.get("code") != 100:
        await bot.send_message(user_tg_id, f"❌ تایید پرداخت ناموفق: {res}")
        return {"ok": False, "verify": res}
    async for session in get_db():
        o = await session.get(Order, order_id)
        o.status = "paid"
        p = Payment(order_id=order_id, status="verified", raw_cb_json=json.dumps(res), verified_at=datetime.datetime.utcnow())
        session.add(p); await session.commit()
    from app.bot.handlers.admin import _provision_and_send
    await _provision_and_send(order_id, bot)
    return {"ok": True}

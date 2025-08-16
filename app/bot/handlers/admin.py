from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, delete, func
from app.config import get_settings
from app.db import get_db
from app.models import Panel, Plan, Inbound, Order
from app.security.crypto import encrypt
from app.marzban.client import MarzbanClient

router = Router()
settings = get_settings()

class ConnectPanel(StatesGroup):
    label = State()
    base_url = State()
    username = State()
    password = State()

@router.message(Command("admin"))
async def admin_menu(m: types.Message):
    if m.from_user.id not in settings.admin_ids:
        return await m.answer("❌ دسترسی ندارید.")
    await m.answer(
        "🛠️ پنل ادمین:\n"
        "• /connect_panel — اتصال پنل مرزبان با یوزر/پسورد\n"
        "• /add_plan — افزودن پلن فروش\n"
        "• /bind_inbounds — اتصال پلن به اینباندها\n"
        "• /list_panels — لیست پنل‌ها\n"
        "• /list_plans — لیست پلن‌ها\n"
        "• /orders_pending — سفارش‌های در انتظار تایید\n"
        "• /stats — آمار فروش"
    )

@router.message(Command("connect_panel"))
async def connect_panel_cmd(m: types.Message, state: FSMContext):
    if m.from_user.id not in settings.admin_ids:
        return await m.answer("❌ دسترسی ندارید.")
    await state.set_state(ConnectPanel.label)
    await m.answer("🏷️ برچسب پنل را وارد کنید (مثلاً Europe-1):")

@router.message(ConnectPanel.label)
async def cp_label(m: types.Message, state: FSMContext):
    await state.update_data(label=m.text.strip())
    await state.set_state(ConnectPanel.base_url)
    await m.answer("🌐 آدرس پنل مرزبان (https://panel.example.com):")

@router.message(ConnectPanel.base_url)
async def cp_baseurl(m: types.Message, state: FSMContext):
    await state.update_data(base_url=m.text.strip())
    await state.set_state(ConnectPanel.username)
    await m.answer("👤 نام‌کاربری ادمین مرزبان:")

@router.message(ConnectPanel.username)
async def cp_username(m: types.Message, state: FSMContext):
    await state.update_data(username=m.text.strip())
    await state.set_state(ConnectPanel.password)
    await m.answer("🔒 کلمه‌عبور:")

@router.message(ConnectPanel.password)
async def cp_password(m: types.Message, state: FSMContext):
    d = await state.get_data()
    panel = Panel(owner_tg_id=m.from_user.id, label=d["label"], base_url=d["base_url"], username_enc=encrypt(d["username"]), password_enc=encrypt(m.text.strip()), currency="IRT")
    async for session in get_db():
        session.add(panel); await session.flush()
        client = MarzbanClient(panel.base_url, panel.username_enc, panel.password_enc, panel.api_token_enc)
        data = await client.list_inbounds()
        await session.execute(delete(Inbound).where(Inbound.panel_id == panel.id))
        items = data if isinstance(data, list) else data.get("items", [])
        for it in items:
            inbound = Inbound(panel_id=panel.id, tag=it.get("tag","-"), protocol=it.get("protocol","-"), listen=it.get("listen"), port=str(it.get("port","")))
            session.add(inbound)
        await session.commit()
    await state.clear()
    await m.answer("✅ پنل وصل شد و لیست اینباندها ذخیره شد. سپس: /add_plan و بعد /bind_inbounds.")

class AddPlan(StatesGroup):
    panel_id = State()
    name = State()
    duration = State()
    data_gb = State()
    price = State()

@router.message(Command("add_plan"))
async def add_plan_cmd(m: types.Message, state: FSMContext):
    if m.from_user.id not in settings.admin_ids:
        return await m.answer("❌ دسترسی ندارید.")
    rows = []
    async for session in get_db():
        res = await session.execute(select(Panel).where(Panel.is_active==True).order_by(Panel.priority))
        rows = res.scalars().all()
    if not rows:
        return await m.answer("هیچ پنل فعالی یافت نشد. اول /connect_panel را انجام دهید.")
    text = "پنل مورد نظر را با شناسه عددی انتخاب کنید:\n" + "\n".join([f"{p.id}) {p.label} ({p.currency})" for p in rows])
    await state.set_state(AddPlan.panel_id); await m.answer(text)

@router.message(AddPlan.panel_id, F.text.regexp(r"^\d+$"))
async def set_plan_panel(m: types.Message, state: FSMContext):
    await state.update_data(panel_id=int(m.text.strip()))
    await state.set_state(AddPlan.name)
    await m.answer("نام پلن؟ (مثلاً: 100GB/30D)")

@router.message(AddPlan.name)
async def set_plan_name(m: types.Message, state: FSMContext):
    await state.update_data(name=m.text.strip())
    await state.set_state(AddPlan.duration)
    await m.answer("مدت (روز):")

@router.message(AddPlan.duration, F.text.regexp(r"^\d+$"))
async def set_plan_duration(m: types.Message, state: FSMContext):
    await state.update_data(duration=int(m.text.strip()))
    await state.set_state(AddPlan.data_gb)
    await m.answer("حجم (GB):")

@router.message(AddPlan.data_gb, F.text.regexp(r"^\d+$"))
async def set_plan_data(m: types.Message, state: FSMContext):
    await state.update_data(data_gb=int(m.text.strip()))
    await state.set_state(AddPlan.price)
    await m.answer("قیمت:")

@router.message(AddPlan.price)
async def finalize_plan(m: types.Message, state: FSMContext):
    d = await state.get_data()
    plan = Plan(panel_id=d["panel_id"], name=d["name"], duration_days=d["duration"], data_gb=d["data_gb"], price=float(m.text.strip()), currency="IRT")
    async for session in get_db(): session.add(plan); await session.commit()
    await state.clear(); await m.answer("✅ پلن ثبت شد. برای اتصال اینباندها: /bind_inbounds")

class BindInbounds(StatesGroup):
    plan_id = State()

@router.message(Command("bind_inbounds"))
async def bind_inbounds_cmd(m: types.Message, state: FSMContext):
    if m.from_user.id not in settings.admin_ids: return await m.answer("❌ دسترسی ندارید.")
    async for session in get_db():
        res = await session.execute(select(Plan).where(Plan.is_active==True).order_by(Plan.id.desc()))
        plans = res.scalars().all()
    if not plans: return await m.answer("هیچ پلنی ندارید. اول /add_plan را انجام دهید.")
    kb = types.InlineKeyboardMarkup(inline_keyboard=[[types.InlineKeyboardButton(text=f"{p.id} • {p.name}", callback_data=f"bindplan:{p.id}")] for p in plans])
    await state.set_state(BindInbounds.plan_id); await m.answer("一个 پلن را برای اتصال به اینباندها انتخاب کن:", reply_markup=kb)

@router.callback_query(lambda c: c.data.startswith("bindplan:"))
async def pick_plan(cb: types.CallbackQuery, state: FSMContext):
    from sqlalchemy import select
    plan_id = int(cb.data.split(":",1)[1]); await state.update_data(plan_id=plan_id)
    async for session in get_db():
        plan = await session.get(Plan, plan_id)
        res = await session.execute(select(Inbound).where(Inbound.panel_id==plan.panel_id)); inbs = res.scalars().all()
        current = {ib.id for ib in plan.inbounds}; rows = []
        for ib in inbs:
            mark = "✅" if ib.id in current else "❌"
            rows.append([types.InlineKeyboardButton(text=f"{mark} {ib.tag} ({ib.protocol})", callback_data=f"toggleinb:{plan_id}:{ib.id}")])
        rows.append([types.InlineKeyboardButton(text="تمام", callback_data="binddone")])
        kb = types.InlineKeyboardMarkup(inline_keyboard=rows)
        await cb.message.edit_text(f"تنظیم اینباندهای پلن #{plan_id}", reply_markup=kb)
    await cb.answer()

@router.callback_query(lambda c: c.data.startswith("toggleinb:"))
async def toggle_inb(cb: types.CallbackQuery):
    _, plan_id, inbound_id = cb.data.split(":"); plan_id = int(plan_id); inbound_id = int(inbound_id)
    async for session in get_db():
        plan = await session.get(Plan, plan_id); inbound = await session.get(Inbound, inbound_id)
        if inbound in plan.inbounds: plan.inbounds.remove(inbound)
        else: plan.inbounds.append(inbound)
        await session.commit(); await cb.answer("به‌روزرسانی شد")

@router.callback_query(lambda c: c.data == "binddone")
async def bind_done(cb: types.CallbackQuery):
    await cb.message.edit_text("✅ تنظیم اینباندهای پلن ذخیره شد."); await cb.answer()

@router.message(Command("list_panels"))
async def list_panels(m: types.Message):
    if m.from_user.id not in settings.admin_ids: return await m.answer("❌ دسترسی ندارید.")
    async for session in get_db():
        from sqlalchemy import select; res = await session.execute(select(Panel).order_by(Panel.id)); rows = res.scalars().all()
    if not rows: return await m.answer("هیچ پنلی ثبت نشده.")
    msg = "📋 پنل‌ها:\n" + "\n".join([f"{p.id}) {p.label} — {p.base_url}" for p in rows]); await m.answer(msg)

@router.message(Command("list_plans"))
async def list_plans(m: types.Message):
    if m.from_user.id not in settings.admin_ids: return await m.answer("❌ دسترسی ندارید.")
    async for session in get_db():
        from sqlalchemy import select; res = await session.execute(select(Plan).order_by(Plan.id)); rows = res.scalars().all()
    if not rows: return await m.answer("هیچ پلنی ثبت نشده.")
    msg = "📋 پلن‌ها:\n" + "\n".join([f"{p.id}) {p.name} — {p.price} {p.currency}" for p in rows]); await m.answer(msg)

@router.message(Command("orders_pending"))
async def orders_pending(m: types.Message):
    if m.from_user.id not in settings.admin_ids: return await m.answer("❌ دسترسی ندارید.")
    async for session in get_db():
        from sqlalchemy import select; res = await session.execute(select(Order).where(Order.status=="pending").order_by(Order.id)); rows = res.scalars().all()
    if not rows: return await m.answer("سفارش معوق نداریم.")
    msg = "🕘 سفارش‌های در انتظار:\n" + "\n".join([f"#{o.id} | {o.provider} | {o.amount} {o.currency} | plan={o.plan_id} | tg={o.user_tg_id}" for o in rows])
    await m.answer(msg + "\nتایید دستی: /confirm_order <id>")

@router.message(Command("confirm_order"))
async def confirm_order(m: types.Message):
    if m.from_user.id not in settings.admin_ids: return await m.answer("❌ دسترسی ندارید.")
    parts = m.text.strip().split()
    if len(parts) != 2 or not parts[1].isdigit(): return await m.answer("فرمت: /confirm_order 123")
    oid = int(parts[1])
    async for session in get_db():
        o = await session.get(Order, oid)
        if not o: return await m.answer("سفارش یافت نشد.")
        o.status = "paid"; await session.commit()
    await m.answer(f"✅ سفارش #{oid} تایید شد. درحال صدور کانفیگ…")
    await _provision_and_send(oid, m.bot)

@router.message(Command("stats"))
async def stats(m: types.Message):
    if m.from_user.id not in settings.admin_ids: return await m.answer("❌ دسترسی ندارید.")
    async for session in get_db():
        from sqlalchemy import select; total = (await session.execute(select(func.count()).select_from(Order))).scalar()
        pending = (await session.execute(select(func.count()).select_from(Order).where(Order.status=="pending"))).scalar()
    await m.answer(f"📈 آمار:\nکل سفارش‌ها: {total}\nدر انتظار: {pending}")

async def _provision_and_send(order_id: int, bot):
    from app.models import Order, Plan, Panel
    from app.marzban.client import MarzbanClient
    async for session in get_db():
        o = await session.get(Order, order_id)
        if not o: return
        p = await session.get(Plan, o.plan_id)
        panel = await session.get(Panel, p.panel_id)
        uname = f"tg{o.user_tg_id}_{o.id}"
        cli = MarzbanClient(panel.base_url, panel.username_enc, panel.password_enc, panel.api_token_enc)
        data = await cli.create_user(uname, p.duration_days, p.data_gb)
        try:
            links = await cli.user_links(uname)
        except Exception:
            links = None
    text = "✅ سفارش شما فعال شد.\n"
    text += ("🔗 لینک‌ها:\n" + str(links)) if links else ("کاربر ایجاد شد: " + uname + " — لطفاً از پنل لینک‌ها را بررسی کنید.")
    await bot.send_message(o.user_tg_id, text)

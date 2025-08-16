import httpx
from app.config import get_settings
settings = get_settings()

async def create_invoice(amount: float, order_id: str, callback_url: str):
    headers = {"x-api-key": settings.NOWPAY_API_KEY}
    payload = {"price_amount": amount, "price_currency": "USD", "order_id": order_id, "ipn_callback_url": callback_url}
    async with httpx.AsyncClient(timeout=20) as cx:
        r = await cx.post("https://api.nowpayments.io/v1/invoice", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

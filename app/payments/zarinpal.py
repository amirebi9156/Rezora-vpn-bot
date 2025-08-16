import httpx
from app.config import get_settings

settings = get_settings()

ZP_BASE = "https://sandbox.zarinpal.com/pg/rest/v4" if settings.ZARINPAL_SANDBOX else "https://api.zarinpal.com/pg/rest/v4"
ZP_GATE = "https://sandbox.zarinpal.com/pg/StartPay/" if settings.ZARINPAL_SANDBOX else "https://www.zarinpal.com/pg/StartPay/"

async def create_payment(amount: int, description: str, callback_url: str):
    if not settings.ZARINPAL_MERCHANT_ID:
        raise RuntimeError("Zarinpal Merchant ID not set")
    payload = {"merchant_id": settings.ZARINPAL_MERCHANT_ID, "amount": amount, "description": description, "callback_url": callback_url}
    async with httpx.AsyncClient(timeout=20) as cx:
        r = await cx.post(f"{ZP_BASE}/payment/request.json", json=payload)
        r.raise_for_status()
        data = r.json()
        if not data.get("data") or "authority" not in data["data"]:
            raise RuntimeError(f"ZP bad response: {data}")
        return data["data"]["authority"], ZP_GATE + data["data"]["authority"]

async def verify_payment(amount: int, authority: str):
    payload = {"merchant_id": settings.ZARINPAL_MERCHANT_ID, "amount": amount, "authority": authority}
    async with httpx.AsyncClient(timeout=20) as cx:
        r = await cx.post(f"{ZP_BASE}/payment/verify.json", json=payload)
        r.raise_for_status()
        return r.json()

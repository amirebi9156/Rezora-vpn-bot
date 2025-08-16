from pydantic_settings import BaseSettings
from pydantic import AnyUrl
from functools import lru_cache
import secrets,string,logging

log = logging.getLogger("config")

class Settings(BaseSettings):
    BOT_TOKEN: str
    ADMIN_IDS: str
    BASE_URL: AnyUrl | None = None
    WEBHOOK_SECRET: str | None = None

    DATABASE_URL: str
    REDIS_URL: str

    FERNET_KEY: str | None = None

    ZARINPAL_MERCHANT_ID: str | None = None
    ZARINPAL_SANDBOX: bool = True
    NOWPAY_API_KEY: str | None = None
    C2C_CARD_NUMBER: str | None = None

    SHOP_TITLE: str = "Rezora VPN Shop"
    CURRENCY: str = "IRT"

    class Config:
        env_file = ".env"

    @property
    def admin_ids(self) -> set[int]:
        return {int(x) for x in self.ADMIN_IDS.split(',') if x.strip()}

def _rand(n=72):
    return ''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(n))

@lru_cache
def get_settings():
    s = Settings()
    if not s.WEBHOOK_SECRET:
        s.WEBHOOK_SECRET = _rand()
        log.warning("WEBHOOK_SECRET was empty; generated volatile secret. Use installer for persistent one.")
    if not s.FERNET_KEY:
        s.FERNET_KEY = _rand(44)
        log.warning("FERNET_KEY was empty; generated volatile key. Use installer for persistent one.")
    return s

settings = get_settings()

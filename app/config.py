from pydantic_settings import BaseSettings
from pydantic import AnyUrl
from functools import lru_cache
import secrets, string, logging, os, base64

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
        return {int(x) for x in self.ADMIN_IDS.split(",") if x.strip()}

def _rand_secret(n=72):
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))

def _gen_fernet_key() -> str:
    # Fernet expects a urlsafe base64-encoded 32-byte key
    return base64.urlsafe_b64encode(os.urandom(32)).decode()

@lru_cache
def get_settings():
    s = Settings()
    if not s.WEBHOOK_SECRET:
        s.WEBHOOK_SECRET = _rand_secret()
        log.warning("WEBHOOK_SECRET was empty; generated runtime value (installer persists it).")
    if not s.FERNET_KEY:
        # Volatile fallback; installer should persist a valid Fernet key
        s.FERNET_KEY = _gen_fernet_key()
        log.warning("FERNET_KEY was empty; generated a volatile valid Fernet key (installer persists it).")
    return s

settings = get_settings()

from cryptography.fernet import Fernet
from app.config import get_settings

def _f():
    key = get_settings().FERNET_KEY
    if not key:
        raise RuntimeError("FERNET_KEY not set")
    return Fernet(key.encode())

def encrypt(s: str) -> str:
    return _f().encrypt(s.encode()).decode()

def decrypt(s: str) -> str:
    return _f().decrypt(s.encode()).decode()

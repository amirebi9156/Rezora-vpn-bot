import httpx, time
from app.security.crypto import decrypt

class MarzbanClient:
    def __init__(self, base_url: str, username_enc: str | None, password_enc: str | None, api_token_enc: str | None = None):
        self.base_url = base_url.rstrip("/")
        self._username_enc = username_enc
        self._password_enc = password_enc
        self._token_enc = api_token_enc
        self._token_cache: tuple[str, float] | None = None

    async def _login_if_needed(self):
        if self._token_cache and self._token_cache[1] > time.time() + 30:
            return self._token_cache[0]
        if self._token_enc:
            tok = decrypt(self._token_enc)
            self._token_cache = (tok, time.time() + 3600)
            return tok
        username = decrypt(self._username_enc) if self._username_enc else None
        password = decrypt(self._password_enc) if self._password_enc else None
        if not username or not password:
            raise RuntimeError("No credentials provided for Marzban login")
        async with httpx.AsyncClient(timeout=20) as cx:
            r = await cx.post(f"{self.base_url}/api/admin/token", json={"username": username, "password": password})
            r.raise_for_status()
            data = r.json()
            token = data.get("access_token") or data.get("token")
            if not token:
                raise RuntimeError("Could not get JWT from Marzban")
            self._token_cache = (token, time.time() + 3600)
            return token

    async def _auth_headers(self) -> dict:
        tok = await self._login_if_needed()
        return {"Authorization": f"Bearer {tok}"}

    async def create_user(self, username: str, expire_days: int, data_gb: int):
        payload = {
            "username": username,
            "proxies": {"vless": [{}]},
            "expire": expire_days * 24 * 3600,
            "data_limit": int(data_gb * 1024**3),
        }
        async with httpx.AsyncClient(timeout=30) as cx:
            r = await cx.post(f"{self.base_url}/api/users", headers=await self._auth_headers(), json=payload)
            r.raise_for_status()
            return r.json()

    async def list_inbounds(self):
        async with httpx.AsyncClient(timeout=20) as cx:
            r = await cx.get(f"{self.base_url}/api/inbounds", headers=await self._auth_headers())
            r.raise_for_status()
            return r.json()

    async def user_links(self, username: str):
        async with httpx.AsyncClient(timeout=20) as cx:
            r = await cx.get(f"{self.base_url}/api/user/{username}/links", headers=await self._auth_headers())
            r.raise_for_status()
            return r.json()

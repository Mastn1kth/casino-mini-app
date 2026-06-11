import hashlib
import hmac
import time
from urllib.parse import parse_qsl

import jwt as pyjwt

from config import settings


def verify_telegram_init(init_data: str) -> dict | None:
    try:
        params = dict(parse_qsl(init_data))
        hash_val = params.pop("hash", "")
        items = sorted(f"{k}={v}" for k, v in params.items())
        data_check = "\n".join(items)

        secret = hmac.new(b"WebAppData", settings.bot_token.encode(), hashlib.sha256).digest()
        expected = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()

        if not hmac.compare_digest(expected, hash_val):
            return None
        auth_date = int(params.get("auth_date", "0"))
        now = int(time.time())
        if auth_date > now + 30 or now - auth_date > settings.telegram_auth_max_age_seconds:
            return None

        user = params.get("user")
        if user:
            import json
            return json.loads(user)
        return params
    except Exception:
        return None


def create_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + settings.jwt_expire_hours * 3600,
    }
    return pyjwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def verify_token(token: str) -> str | None:
    try:
        payload = pyjwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        return payload.get("sub")
    except pyjwt.PyJWTError:
        return None


def generate_server_seed() -> str:
    import secrets
    return secrets.token_hex(32)


def generate_client_seed() -> str:
    import secrets
    return secrets.token_urlsafe(16)

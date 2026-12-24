from datetime import timedelta
from hashlib import sha256


SESSION_COOKIE = "authbridge_session"
SESSION_LIFETIME = timedelta(hours=8)


def hash_session_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()

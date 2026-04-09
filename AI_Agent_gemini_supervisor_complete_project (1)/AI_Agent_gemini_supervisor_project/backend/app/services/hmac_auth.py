import hashlib
import hmac
import time
from fastapi import HTTPException
from config import settings


def verify_hmac(agent_id: str | None, timestamp: str | None, nonce: str | None, signature: str | None):
    if not agent_id or not timestamp or not nonce or not signature:
        raise HTTPException(status_code=401, detail="Missing agent auth headers")
    try:
        ts = int(timestamp)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid timestamp") from exc
    if abs(int(time.time()) - ts) > 300:
        raise HTTPException(status_code=401, detail="Timestamp expired")
    payload = f"{agent_id}{timestamp}{nonce}".encode()
    expected = hmac.new(settings.agent_secret.encode(), payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=401, detail="Invalid HMAC signature")

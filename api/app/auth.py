# api/app/auth.py
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field

# ───────────────────── Firestore ─────────────────────
try:
    # если в проекте уже есть get_db() — используем его
    from .db_fire import get_db  # type: ignore
except Exception:
    # запасной вариант — создаём клиент напрямую
    from google.cloud import firestore  # type: ignore

    def get_db():
        return firestore.Client()

USERS_COLLECTION = os.getenv("FS_USERS_COLLECTION", "users")

def _users_col():
    db = get_db()
    return db.collection(USERS_COLLECTION)

# ───────────────────── Безопасность / токены ─────────────────────
AUTH_SECRET = os.getenv("AUTH_SECRET", "dev-secret-change-me")
ACCESS_TOKEN_EXPIRE_MIN = int(os.getenv("AUTH_EXPIRE_MIN", "43200"))  # по умолчанию 30 суток

def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("utf-8")

def _b64url_json(obj: Any) -> str:
    return _b64url(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))

def _sign(data: bytes) -> str:
    mac = hmac.new(AUTH_SECRET.encode("utf-8"), data, hashlib.sha256).digest()
    return _b64url(mac)

def create_token(sub: str, extra: Optional[Dict[str, Any]] = None, expires_minutes: Optional[int] = None) -> str:
    """Простой JWT-подобный токен: base64url(header).base64url(payload).base64url(hmac).
    Использует только stdlib (HMAC-SHA256)."""
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    exp = now + int(expires_minutes or ACCESS_TOKEN_EXPIRE_MIN) * 60
    payload = {"sub": sub, "iat": now, "exp": exp}
    if extra:
        payload.update(extra)

    head = _b64url_json(header)
    body = _b64url_json(payload)
    msg = f"{head}.{body}".encode("utf-8")
    sig = _sign(msg)
    return f"{head}.{body}.{sig}"

def decode_token(token: str) -> Dict[str, Any]:
    try:
        head_b64, body_b64, sig = token.split(".")
    except ValueError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token")

    msg = f"{head_b64}.{body_b64}".encode("utf-8")
    good_sig = _sign(msg)
    if not hmac.compare_digest(sig, good_sig):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bad signature")

    # восстановим payload
    padded = body_b64 + "=" * (-len(body_b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bad payload")

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")

    return payload

# ───────────────────── Пароли (stdlib) ─────────────────────
# формат хранения: "sha256$<salt>$<hex_digest>"
def _hash_password(password: str) -> str:
    salt = _b64url(os.urandom(16))
    h = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"sha256${salt}${h}"

def _verify_password(password: str, stored: str) -> bool:
    try:
        alg, salt, hex_digest = stored.split("$")
        if alg != "sha256":
            return False
    except Exception:
        return False
    calc = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return hmac.compare_digest(calc, hex_digest)

# ───────────────────── Модели запросов/ответов ─────────────────────
class RegisterBody(BaseModel):
    name: str = ""
    email: EmailStr
    password: str = Field(min_length=6)

class LoginBody(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]

class MeResponse(BaseModel):
    id: str
    email: str
    name: str
    progress: Dict[str, int] = {}

# ───────────────────── Прогресс пользователя ─────────────────────
def get_user_progress(user_id: str) -> Dict[str, int]:
    snap = _users_col().document(user_id).get()
    if not snap.exists:
        return {}
    data = snap.to_dict() or {}
    return dict(data.get("progress") or {})

def set_user_progress(user_id: str, progress: Dict[str, int]) -> None:
    _users_col().document(user_id).set({"progress": progress}, merge=True)

def bump_user_progress(user_id: str, subject: str, passed_level: int) -> int:
    """Обновляет progress[subject] до max(текущий, passed_level)."""
    ref = _users_col().document(user_id)
    snap = ref.get()
    progress = {}
    if snap.exists and snap.to_dict():
        progress = dict(snap.to_dict().get("progress") or {})
    current = int(progress.get(subject, 0))
    new_val = max(current, int(passed_level))
    progress[subject] = new_val
    ref.set({"progress": progress}, merge=True)
    return new_val

# ───────────────────── Текущий пользователь ─────────────────────
def get_current_user(request: Request) -> Dict[str, Any]:
    auth = request.headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = auth.split(" ", 1)[1].strip()
    payload = decode_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No subject in token")

    doc = _users_col().document(user_id).get()
    if not doc.exists:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    u = doc.to_dict() or {}
    return {"id": user_id, "email": u.get("email", ""), "name": u.get("name", "")}

# ───────────────────── Роутер: /auth/... и /me ─────────────────────
router = APIRouter()

@router.post("/auth/register", response_model=TokenResponse)
def auth_register(body: RegisterBody):
    email_lower = body.email.lower().strip()
    # Проверка: есть ли такой email
    q = _users_col().where("email_lower", "==", email_lower).limit(1).stream()
    for _ in q:
        raise HTTPException(status_code=409, detail="Email already registered")

    user_id = os.getenv("FORCE_USER_ID") or str(os.urandom(16).hex())
    doc = _users_col().document(user_id)
    doc.set({
        "name": body.name.strip(),
        "email": body.email,
        "email_lower": email_lower,
        "password": _hash_password(body.password),
        "created_at": int(time.time()),
        "progress": {},
    })
    token = create_token(user_id, {"email": body.email})
    return {"access_token": token, "user": {"id": user_id, "email": body.email, "name": body.name}}

@router.post("/auth/login", response_model=TokenResponse)
def auth_login(body: LoginBody):
    email_lower = body.email.lower().strip()
    # Находим пользователя по email_lower
    matches = list(_users_col().where("email_lower", "==", email_lower).limit(1).stream())
    if not matches:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    snap = matches[0]
    data = snap.to_dict() or {}
    if not _verify_password(body.password, data.get("password", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    user_id = snap.id
    token = create_token(user_id, {"email": data.get("email", "")})
    return {"access_token": token, "user": {"id": user_id, "email": data.get("email", ""), "name": data.get("name", "")}}

@router.get("/me", response_model=MeResponse)
def me(user: Dict[str, Any] = Depends(get_current_user)):
    prog = get_user_progress(user["id"])
    return {"id": user["id"], "email": user.get("email", ""), "name": user.get("name", ""), "progress": prog}

from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from accounting.access import get_user, user_permissions
from accounting.config import JWT_EXPIRE_HOURS, database_path
from accounting.database import connect, transaction
from accounting.errors import LedgerError

bearer = HTTPBearer(auto_error=False)


def get_conn():
    conn = connect(os.environ.get("ANAS_DB") or database_path(), seed=True)
    try:
        yield conn
    finally:
        conn.close()


def jwt_secret(conn) -> str:
    row = conn.execute("SELECT value FROM meta WHERE key = 'jwt_secret'").fetchone()
    if row:
        return row["value"]
    secret = secrets.token_urlsafe(48)
    with transaction(conn):
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('jwt_secret', ?) ON CONFLICT(key) DO NOTHING",
            (secret,),
        )
    row = conn.execute("SELECT value FROM meta WHERE key = 'jwt_secret'").fetchone()
    return row["value"] if row else secret


def make_token(conn, user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=JWT_EXPIRE_HOURS)).timestamp()),
    }
    return jwt.encode(payload, jwt_secret(conn), algorithm="HS256")


def current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    conn=Depends(get_conn),
):
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "يلزم تسجيل الدخول.")
    try:
        payload = jwt.decode(creds.credentials, jwt_secret(conn), algorithms=["HS256"])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "الجلسة منتهية أو غير صالحة.") from exc
    user = get_user(conn, user_id)
    if user is None or not user["active"]:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "الحساب غير موجود أو متوقف.")
    return user


def require(*codes: str):
    def checker(user=Depends(current_user), conn=Depends(get_conn)):
        owned = user_permissions(conn, user["id"])
        missing = [code for code in codes if code not in owned]
        if missing:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "ليست لديك صلاحية لهذا الإجراء.")
        return user

    return checker


def ledger_error(exc: LedgerError) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))

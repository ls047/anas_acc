"""Users, roles, and permissions for the HTTP API."""

from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from datetime import datetime

from accounting.database import transaction
from accounting.errors import LedgerError
from accounting.validate import clean_text

PBKDF2_ROUNDS = 200_000

PERMISSIONS = (
    ("overview.read", "عرض النظرة العامة", "التقارير"),
    ("products.read", "عرض الأصناف", "الأصناف"),
    ("products.write", "تعديل الأصناف", "الأصناف"),
    ("suppliers.read", "عرض الموردين", "الموردون"),
    ("suppliers.write", "تعديل الموردين", "الموردون"),
    ("prices.read", "عرض قائمة الأسعار", "الأسعار"),
    ("prices.write", "تسجيل أسعار الموردين", "الأسعار"),
    ("purchases.read", "عرض المشتريات", "الدفاتر"),
    ("purchases.write", "استلام بضاعة", "الدفاتر"),
    ("sales.read", "عرض المبيعات", "الدفاتر"),
    ("sales.write", "تسجيل بيع", "الدفاتر"),
    ("stock.read", "عرض المخزون", "المخزون"),
    ("stock.write", "تسوية المخزون", "المخزون"),
    ("stock.transfer", "تحويل بين الفروع", "المخزون"),
    ("stores.manage", "إدارة الفروع", "النظام"),
    ("expenses.read", "عرض المصروفات", "المصروفات"),
    ("expenses.write", "تعديل المصروفات", "المصروفات"),
    ("reports.read", "عرض التقارير", "التقارير"),
    ("users.manage", "إدارة المستخدمين", "النظام"),
    ("roles.manage", "إدارة الأدوار والصلاحيات", "النظام"),
)

_ADMIN_CODES = tuple(code for code, _, _ in PERMISSIONS)
_ACCOUNTANT_CODES = tuple(code for code, _, _ in PERMISSIONS if not code.endswith(".manage"))
_CASHIER_CODES = ("overview.read", "products.read", "sales.read", "sales.write")


def _now() -> str:
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def _clean_password(value: object) -> str:
    return str(value if value is not None else "").strip()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return f"pbkdf2${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        kind, salt_hex, digest_hex = stored.split("$", 2)
    except ValueError:
        return False
    if kind != "pbkdf2":
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ROUNDS)
    return hmac.compare_digest(check.hex(), digest_hex)


def _clean_username(value: object) -> str:
    username = clean_text(value, limit=40).lower()
    for mark in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c", "\u202d", "\u202e"):
        username = username.replace(mark, "")
    if not username:
        raise LedgerError("أدخل اسم المستخدم.")
    allowed = set("abcdefghijklmnopqrstuvwxyz0123456789._-")
    if any(char not in allowed for char in username):
        raise LedgerError("سجل الدخول باسم الدخول اللاتيني (مثل ls047)، لا بالاسم الظاهر.")
    return username


def ensure_access(conn: sqlite3.Connection) -> None:
    conn.executemany(
        """
        INSERT INTO permissions (code, label, group_name)
        VALUES (?, ?, ?)
        ON CONFLICT(code) DO UPDATE SET label = excluded.label, group_name = excluded.group_name
        """,
        PERMISSIONS,
    )
    if conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]:
        return
    password = os.environ.get("ANAS_ADMIN_PASSWORD", "admin123")
    with transaction(conn):
        admin_role = conn.execute(
            "INSERT INTO roles (name, description, is_system, created_at) VALUES (?, ?, 1, ?)",
            ("مدير", "كل الصلاحيات", _now()),
        ).lastrowid
        accountant = conn.execute(
            "INSERT INTO roles (name, description, is_system, created_at) VALUES (?, ?, 0, ?)",
            ("محاسب", "الدفاتر والتقارير دون إدارة المستخدمين", _now()),
        ).lastrowid
        cashier = conn.execute(
            "INSERT INTO roles (name, description, is_system, created_at) VALUES (?, ?, 0, ?)",
            ("كاشير", "المبيعات وعرض الأصناف", _now()),
        ).lastrowid
        _set_role_permissions(conn, admin_role, _ADMIN_CODES)
        _set_role_permissions(conn, accountant, _ACCOUNTANT_CODES)
        _set_role_permissions(conn, cashier, _CASHIER_CODES)
        user_id = conn.execute(
            """
            INSERT INTO users (username, display_name, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            ("admin", "المدير", hash_password(password), _now()),
        ).lastrowid
        conn.execute("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", (user_id, admin_role))


def _set_role_permissions(conn: sqlite3.Connection, role_id: int, codes: tuple[str, ...] | list[str]) -> None:
    conn.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
    conn.executemany(
        "INSERT INTO role_permissions (role_id, permission_code) VALUES (?, ?)",
        [(role_id, code) for code in codes],
    )


def list_permissions(conn: sqlite3.Connection) -> list[dict]:
    return [
        {"code": row["code"], "label": row["label"], "group": row["group_name"]}
        for row in conn.execute("SELECT code, label, group_name FROM permissions ORDER BY group_name, code")
    ]


def user_permissions(conn: sqlite3.Connection, user_id: int) -> set[str]:
    rows = conn.execute(
        """
        SELECT DISTINCT rp.permission_code, r.is_system
        FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        JOIN role_permissions rp ON rp.role_id = r.id
        WHERE ur.user_id = ?
        """,
        (user_id,),
    ).fetchall()
    codes = {row["permission_code"] for row in rows}
    if any(row["is_system"] for row in rows):
        codes.update(_ADMIN_CODES)
    return codes


def get_user(conn: sqlite3.Connection, user_id: int) -> dict | None:
    row = conn.execute(
        "SELECT id, username, display_name, active, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return _user_dict(conn, row) if row else None


def authenticate(conn: sqlite3.Connection, username: object, password: str) -> dict:
    needle = clean_text(username, limit=80)
    if not needle:
        raise LedgerError("أدخل اسم المستخدم.")
    row = None
    try:
        clean = _clean_username(needle)
    except LedgerError:
        clean = None
    if clean:
        row = conn.execute(
            "SELECT id, username, display_name, active, created_at, password_hash FROM users WHERE username = ?",
            (clean,),
        ).fetchone()
    if row is None:
        matches = list(
            conn.execute(
                """
                SELECT id, username, display_name, active, created_at, password_hash
                FROM users
                WHERE lower(display_name) = lower(?)
                """,
                (needle,),
            )
        )
        if len(matches) > 1:
            raise LedgerError("يوجد أكثر من حساب بهذا الاسم. استخدم اسم الدخول اللاتيني.")
        row = matches[0] if matches else None
    secret = _clean_password(password)
    if row is None or not verify_password(secret, row["password_hash"]):
        raise LedgerError("اسم المستخدم أو كلمة المرور غير صحيحة.")
    if not row["active"]:
        raise LedgerError("هذا الحساب متوقف.")
    return _user_dict(conn, row)


def count_users(conn: sqlite3.Connection) -> int:
    return int(conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"])


def list_users(conn: sqlite3.Connection, *, limit: int | None = None, offset: int = 0) -> list[dict]:
    sql = "SELECT id, username, display_name, active, created_at FROM users ORDER BY username"
    params: list[object] = []
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend((limit, offset))
    rows = conn.execute(sql, params)
    return [_user_dict(conn, row) for row in rows]


def create_user(
    conn: sqlite3.Connection,
    *,
    username: object,
    display_name: object,
    password: str,
    role_ids: list[int],
    store_ids: list[int] | None = None,
    active: bool = True,
) -> int:
    clean = _clean_username(username)
    name = clean_text(display_name, limit=80)
    if not name:
        raise LedgerError("أدخل الاسم الظاهر.")
    secret = _clean_password(password)
    if not secret or len(secret) < 6:
        raise LedgerError("كلمة المرور ستة أحرف على الأقل.")
    roles = _require_roles(conn, role_ids)
    stores = _require_user_stores(conn, roles, store_ids)
    try:
        with transaction(conn):
            user_id = conn.execute(
                """
                INSERT INTO users (username, display_name, password_hash, active, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (clean, name, hash_password(secret), 1 if active else 0, _now()),
            ).lastrowid
            conn.executemany(
                "INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)",
                [(user_id, role["id"]) for role in roles],
            )
            _write_user_stores(conn, int(user_id), stores)
            return int(user_id)
    except sqlite3.IntegrityError as exc:
        raise LedgerError("اسم المستخدم مستخدم من قبل.") from exc


def update_user(
    conn: sqlite3.Connection,
    user_id: int,
    *,
    display_name: object,
    active: bool,
    username: object | None = None,
    role_ids: list[int] | None = None,
    store_ids: list[int] | None = None,
    password: str | None = None,
) -> None:
    current = get_user(conn, user_id)
    if current is None:
        raise LedgerError("هذا المستخدم غير موجود.")
    if current.get("all_stores"):
        raise LedgerError("لا يمكن تعديل حساب المدير الرئيسي.")
    name = clean_text(display_name, limit=80)
    if not name:
        raise LedgerError("أدخل الاسم الظاهر.")
    new_username = _clean_username(username) if username not in (None, "") else current["username"]
    if not active and _is_last_active_admin(conn, user_id):
        raise LedgerError("لا يمكن إيقاف آخر مدير نشط.")
    roles = _require_roles(conn, role_ids) if role_ids is not None else None
    if roles is not None and not any(role["is_system"] for role in roles) and _is_last_active_admin(conn, user_id):
        raise LedgerError("لا يمكن نزع دور المدير عن آخر مدير نشط.")
    secret = _clean_password(password) if password is not None else ""
    if password is not None and password != "" and len(secret) < 6:
        raise LedgerError("كلمة المرور ستة أحرف على الأقل.")
    with transaction(conn):
        try:
            conn.execute(
                "UPDATE users SET username = ?, display_name = ?, active = ? WHERE id = ?",
                (new_username, name, 1 if active else 0, user_id),
            )
        except sqlite3.IntegrityError as exc:
            raise LedgerError("اسم المستخدم مستخدم من قبل.") from exc
        if secret:
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(secret), user_id))
        if roles is not None:
            conn.execute("DELETE FROM user_roles WHERE user_id = ?", (user_id,))
            conn.executemany(
                "INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)",
                [(user_id, role["id"]) for role in roles],
            )
        if store_ids is not None or roles is not None:
            effective_roles = roles if roles is not None else current["roles"]
            incoming = store_ids if store_ids is not None else [store["id"] for store in current["stores"]]
            stores = _require_user_stores(conn, effective_roles, incoming)
            _write_user_stores(conn, user_id, stores)


def change_password(conn: sqlite3.Connection, user_id: int, current: str, new: str) -> None:
    row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise LedgerError("هذا المستخدم غير موجود.")
    if not verify_password(current, row["password_hash"]):
        raise LedgerError("كلمة المرور الحالية غير صحيحة.")
    if not new or len(new) < 6:
        raise LedgerError("كلمة المرور الجديدة ستة أحرف على الأقل.")
    with transaction(conn):
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new), user_id))


def list_roles(conn: sqlite3.Connection) -> list[dict]:
    roles = []
    for row in conn.execute("SELECT * FROM roles ORDER BY is_system DESC, name"):
        codes = [
            item["permission_code"]
            for item in conn.execute(
                "SELECT permission_code FROM role_permissions WHERE role_id = ? ORDER BY permission_code",
                (row["id"],),
            )
        ]
        if row["is_system"]:
            codes = list(_ADMIN_CODES)
        roles.append(
            {
                "id": row["id"],
                "name": row["name"],
                "description": row["description"],
                "is_system": bool(row["is_system"]),
                "permissions": codes,
            }
        )
    return roles


def create_role(conn: sqlite3.Connection, *, name: object, description: object, permissions: list[str]) -> int:
    clean_name = clean_text(name, limit=80)
    if not clean_name:
        raise LedgerError("أدخل اسم الدور.")
    codes = _require_permission_codes(conn, permissions)
    try:
        with transaction(conn):
            role_id = conn.execute(
                "INSERT INTO roles (name, description, is_system, created_at) VALUES (?, ?, 0, ?)",
                (clean_name, clean_text(description, limit=200), _now()),
            ).lastrowid
            _set_role_permissions(conn, role_id, codes)
            return int(role_id)
    except sqlite3.IntegrityError as exc:
        raise LedgerError("اسم الدور مستخدم من قبل.") from exc


def update_role(
    conn: sqlite3.Connection,
    role_id: int,
    *,
    name: object,
    description: object,
    permissions: list[str],
) -> None:
    role = _require_role(conn, role_id)
    clean_name = clean_text(name, limit=80)
    if not clean_name:
        raise LedgerError("أدخل اسم الدور.")
    codes = _require_permission_codes(conn, permissions)
    try:
        with transaction(conn):
            if not role["is_system"]:
                conn.execute(
                    "UPDATE roles SET name = ?, description = ? WHERE id = ?",
                    (clean_name, clean_text(description, limit=200), role_id),
                )
                _set_role_permissions(conn, role_id, codes)
            else:
                conn.execute(
                    "UPDATE roles SET description = ? WHERE id = ?",
                    (clean_text(description, limit=200), role_id),
                )
    except sqlite3.IntegrityError as exc:
        raise LedgerError("اسم الدور مستخدم من قبل.") from exc


def delete_role(conn: sqlite3.Connection, role_id: int) -> None:
    role = _require_role(conn, role_id)
    if role["is_system"]:
        raise LedgerError("لا يمكن حذف دور النظام.")
    assigned = conn.execute("SELECT COUNT(*) AS n FROM user_roles WHERE role_id = ?", (role_id,)).fetchone()["n"]
    if assigned:
        raise LedgerError("هذا الدور مرتبط بمستخدمين. انزعه عنهم أولًا.")
    with transaction(conn):
        conn.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
        conn.execute("DELETE FROM roles WHERE id = ?", (role_id,))


def _user_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    roles = [
        {"id": item["id"], "name": item["name"], "is_system": bool(item["is_system"])}
        for item in conn.execute(
            """
            SELECT r.id, r.name, r.is_system
            FROM user_roles ur
            JOIN roles r ON r.id = ur.role_id
            WHERE ur.user_id = ?
            ORDER BY r.name
            """,
            (row["id"],),
        )
    ]
    all_stores = any(role["is_system"] for role in roles)
    stores = []
    if not all_stores:
        stores = [
            {"id": item["id"], "code": item["code"], "name": item["name"]}
            for item in conn.execute(
                """
                SELECT s.id, s.code, s.name
                FROM user_stores us
                JOIN stores s ON s.id = us.store_id
                WHERE us.user_id = ?
                ORDER BY s.kind DESC, s.name
                """,
                (row["id"],),
            )
        ]
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "active": bool(row["active"]),
        "created_at": row["created_at"],
        "roles": roles,
        "permissions": sorted(user_permissions(conn, row["id"])),
        "all_stores": all_stores,
        "stores": stores,
    }


def allowed_store_ids(user: dict) -> list[int] | None:
    """None means every branch. An empty list means none."""
    if user.get("all_stores"):
        return None
    return [int(store["id"]) for store in user.get("stores") or []]


def assert_store_access(user: dict, store_id: object) -> int:
    try:
        target = int(store_id)
    except (TypeError, ValueError) as exc:
        raise LedgerError("اختر فرعًا.") from exc
    allowed = allowed_store_ids(user)
    if allowed is None:
        return target
    if target not in allowed:
        raise LedgerError("ليست لديك صلاحية على هذا الفرع.")
    return target


def resolve_store_id(user: dict, store_id: object | None) -> int | None:
    if store_id is None or store_id == "":
        allowed = allowed_store_ids(user)
        if allowed is None:
            return None
        if not allowed:
            raise LedgerError("لم يُحدد لك أي فرع. اطلب من المدير تعيين فرع.")
        return allowed[0]
    return assert_store_access(user, store_id)


def visible_stores(conn: sqlite3.Connection, user: dict, *, active_only: bool = False) -> list[dict]:
    from accounting.catalog import list_stores

    stores = list_stores(conn, active_only=active_only)
    allowed = allowed_store_ids(user)
    if allowed is None or "users.manage" in user.get("permissions", []) or "stores.manage" in user.get("permissions", []):
        return stores
    allowed_set = set(allowed)
    return [store for store in stores if store["id"] in allowed_set]


def _roles_are_unrestricted(roles: list[dict]) -> bool:
    return any(role.get("is_system") for role in roles)


def _require_user_stores(conn: sqlite3.Connection, roles: list[dict], store_ids: list[int] | None) -> list[int]:
    if _roles_are_unrestricted(roles):
        return []
    if not store_ids:
        raise LedgerError("حدد فرعًا واحدًا على الأقل يستطيع هذا المستخدم العمل عليه.")
    unique: list[int] = []
    for store_id in store_ids:
        try:
            value = int(store_id)
        except (TypeError, ValueError) as exc:
            raise LedgerError("اختر فرعًا موجودًا.") from exc
        row = conn.execute("SELECT id, active FROM stores WHERE id = ?", (value,)).fetchone()
        if row is None:
            raise LedgerError("اختر فرعًا موجودًا.")
        if value not in unique:
            unique.append(value)
    return unique


def _write_user_stores(conn: sqlite3.Connection, user_id: int, store_ids: list[int]) -> None:
    conn.execute("DELETE FROM user_stores WHERE user_id = ?", (user_id,))
    conn.executemany(
        "INSERT INTO user_stores (user_id, store_id) VALUES (?, ?)",
        [(user_id, store_id) for store_id in store_ids],
    )


def _require_role(conn: sqlite3.Connection, role_id: int) -> dict:
    row = conn.execute("SELECT * FROM roles WHERE id = ?", (role_id,)).fetchone()
    if row is None:
        raise LedgerError("هذا الدور غير موجود.")
    return {"id": row["id"], "name": row["name"], "is_system": bool(row["is_system"])}


def _require_roles(conn: sqlite3.Connection, role_ids: list[int]) -> list[dict]:
    if not role_ids:
        raise LedgerError("اختر دورًا واحدًا على الأقل.")
    found = []
    for role_id in role_ids:
        found.append(_require_role(conn, int(role_id)))
    return found


def _require_permission_codes(conn: sqlite3.Connection, codes: list[str]) -> list[str]:
    known = {row["code"] for row in conn.execute("SELECT code FROM permissions")}
    unique = []
    for code in codes:
        if code not in known:
            raise LedgerError(f"صلاحية غير معروفة: {code}")
        if code not in unique:
            unique.append(code)
    return unique


def _is_last_active_admin(conn: sqlite3.Connection, user_id: int) -> bool:
    row = conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM users u
        JOIN user_roles ur ON ur.user_id = u.id
        JOIN roles r ON r.id = ur.role_id
        WHERE u.active = 1 AND r.is_system = 1 AND u.id != ?
        """,
        (user_id,),
    ).fetchone()
    return row["n"] == 0

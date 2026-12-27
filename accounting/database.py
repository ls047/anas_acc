"""SQLite connection, schema, and transactions."""

from __future__ import annotations

import sqlite3
from pathlib import Path

_SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS suppliers (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        contact_name TEXT NOT NULL DEFAULT '',
        phone TEXT NOT NULL DEFAULT '',
        email TEXT NOT NULL DEFAULT '',
        address TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY,
        sku TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        unit TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT '',
        reorder_level INTEGER NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
        selling_price INTEGER NOT NULL DEFAULT 0 CHECK (selling_price >= 0),
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS supplier_prices (
        id INTEGER PRIMARY KEY,
        supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
        product_id INTEGER NOT NULL REFERENCES products(id),
        unit_cost INTEGER NOT NULL CHECK (unit_cost >= 0),
        effective_from TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stores (
        id INTEGER PRIMARY KEY,
        code TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        address TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL DEFAULT 'shop',
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_balances (
        product_id INTEGER NOT NULL REFERENCES products(id),
        store_id INTEGER NOT NULL REFERENCES stores(id),
        quantity INTEGER NOT NULL CHECK (quantity >= 0),
        total_value INTEGER NOT NULL CHECK (total_value >= 0),
        updated_at TEXT NOT NULL,
        PRIMARY KEY (product_id, store_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS purchases (
        id INTEGER PRIMARY KEY,
        supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
        purchased_at TEXT NOT NULL,
        reference TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        total_cost INTEGER NOT NULL CHECK (total_cost >= 0),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS purchase_lines (
        id INTEGER PRIMARY KEY,
        purchase_id INTEGER NOT NULL REFERENCES purchases(id),
        product_id INTEGER NOT NULL REFERENCES products(id),
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit_cost INTEGER NOT NULL CHECK (unit_cost >= 0),
        line_total INTEGER NOT NULL CHECK (line_total >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY,
        sold_at TEXT NOT NULL,
        customer_name TEXT NOT NULL DEFAULT '',
        reference TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        total_revenue INTEGER NOT NULL CHECK (total_revenue >= 0),
        total_cogs INTEGER NOT NULL CHECK (total_cogs >= 0),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sale_lines (
        id INTEGER PRIMARY KEY,
        sale_id INTEGER NOT NULL REFERENCES sales(id),
        product_id INTEGER NOT NULL REFERENCES products(id),
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit_price INTEGER NOT NULL CHECK (unit_price >= 0),
        unit_cost INTEGER NOT NULL CHECK (unit_cost >= 0),
        line_revenue INTEGER NOT NULL CHECK (line_revenue >= 0),
        line_cogs INTEGER NOT NULL CHECK (line_cogs >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_adjustments (
        id INTEGER PRIMARY KEY,
        product_id INTEGER NOT NULL REFERENCES products(id),
        quantity_change INTEGER NOT NULL CHECK (quantity_change != 0),
        value_change INTEGER NOT NULL,
        unit_cost INTEGER NOT NULL CHECK (unit_cost >= 0),
        reason TEXT NOT NULL,
        adjusted_at TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY,
        spent_at TEXT NOT NULL,
        category TEXT NOT NULL,
        amount INTEGER NOT NULL CHECK (amount > 0),
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_prices_pair ON supplier_prices(supplier_id, product_id, id)",
    "CREATE INDEX IF NOT EXISTS idx_purchases_date ON purchases(purchased_at)",
    "CREATE INDEX IF NOT EXISTS idx_purchase_lines ON purchase_lines(purchase_id)",
    "CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(sold_at)",
    "CREATE INDEX IF NOT EXISTS idx_sale_lines ON sale_lines(sale_id)",
    "CREATE INDEX IF NOT EXISTS idx_adjustments_date ON stock_adjustments(adjusted_at)",
    "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(spent_at)",
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT NOT NULL UNIQUE,
        display_name TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS roles (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        description TEXT NOT NULL DEFAULT '',
        is_system INTEGER NOT NULL DEFAULT 0 CHECK (is_system IN (0, 1)),
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS permissions (
        code TEXT PRIMARY KEY,
        label TEXT NOT NULL,
        group_name TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS role_permissions (
        role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
        permission_code TEXT NOT NULL REFERENCES permissions(code),
        PRIMARY KEY (role_id, permission_code)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_roles (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
        PRIMARY KEY (user_id, role_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
    """
    CREATE TABLE IF NOT EXISTS user_stores (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        store_id INTEGER NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
        PRIMARY KEY (user_id, store_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_transfers (
        id INTEGER PRIMARY KEY,
        from_store_id INTEGER NOT NULL REFERENCES stores(id),
        to_store_id INTEGER NOT NULL REFERENCES stores(id),
        transferred_at TEXT NOT NULL,
        reference TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_transfer_lines (
        id INTEGER PRIMARY KEY,
        transfer_id INTEGER NOT NULL REFERENCES stock_transfers(id),
        product_id INTEGER NOT NULL REFERENCES products(id),
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit_cost INTEGER NOT NULL CHECK (unit_cost >= 0),
        line_value INTEGER NOT NULL CHECK (line_value >= 0)
    )
    """,
)


class transaction:
    """One immediate write transaction. Rolls back if the body raises."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def __enter__(self) -> sqlite3.Connection:
        self.conn.execute("BEGIN IMMEDIATE")
        return self.conn

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is None:
            self.conn.execute("COMMIT")
        else:
            self.conn.execute("ROLLBACK")
        return False


def init_schema(conn: sqlite3.Connection) -> None:
    for statement in _SCHEMA:
        conn.execute(statement)
    _migrate_schema(conn)


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _add_column(conn: sqlite3.Connection, table: str, name: str, spec: str) -> None:
    if name not in _columns(conn, table):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {spec}")


def _migrate_schema(conn: sqlite3.Connection) -> None:
    _add_column(conn, "products", "barcode", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "products", "brand", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "products", "gender", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "products", "season", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "products", "size", "TEXT NOT NULL DEFAULT ''")
    _add_column(conn, "products", "color", "TEXT NOT NULL DEFAULT ''")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode) WHERE barcode != ''"
    )
    conn.execute("UPDATE products SET barcode = sku WHERE barcode = ''")
    _add_column(conn, "purchases", "store_id", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "sales", "store_id", "INTEGER NOT NULL DEFAULT 0")
    _add_column(conn, "stock_adjustments", "store_id", "INTEGER NOT NULL DEFAULT 0")
    balance_cols = _columns(conn, "stock_balances")
    if "store_id" not in balance_cols:
        conn.execute("ALTER TABLE stock_balances RENAME TO stock_balances_old")
        conn.execute(
            """
            CREATE TABLE stock_balances (
                product_id INTEGER NOT NULL REFERENCES products(id),
                store_id INTEGER NOT NULL REFERENCES stores(id),
                quantity INTEGER NOT NULL CHECK (quantity >= 0),
                total_value INTEGER NOT NULL CHECK (total_value >= 0),
                updated_at TEXT NOT NULL,
                PRIMARY KEY (product_id, store_id)
            )
            """
        )
        store = conn.execute("SELECT id FROM stores ORDER BY id LIMIT 1").fetchone()
        if store is None:
            conn.execute(
                "INSERT INTO stores (code, name, kind, created_at) VALUES ('WH', 'المستودع', 'warehouse', datetime('now'))"
            )
            store = conn.execute("SELECT id FROM stores ORDER BY id LIMIT 1").fetchone()
        conn.execute(
            """
            INSERT INTO stock_balances (product_id, store_id, quantity, total_value, updated_at)
            SELECT product_id, ?, quantity, total_value, updated_at FROM stock_balances_old
            """,
            (store["id"],),
        )
        conn.execute("DROP TABLE stock_balances_old")
        conn.execute("UPDATE purchases SET store_id = ? WHERE store_id = 0", (store["id"],))
        conn.execute("UPDATE sales SET store_id = ? WHERE store_id = 0", (store["id"],))
        conn.execute("UPDATE stock_adjustments SET store_id = ? WHERE store_id = 0", (store["id"],))
    conn.execute("CREATE INDEX IF NOT EXISTS idx_balances_store ON stock_balances(store_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_transfers_date ON stock_transfers(transferred_at)")


def connect(path: str | Path, *, seed: bool = False) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    init_schema(conn)
    if seed and _is_empty(conn):
        from accounting.seed import seed_demo, seed_extra_suppliers, seed_large_demo

        seed_demo(conn)
        seed_large_demo(conn)
        seed_extra_suppliers(conn)
    elif seed:
        from accounting.seed import migrate_english_demo, seed_extra_suppliers, seed_large_demo

        migrate_english_demo(conn)
        seed_large_demo(conn)
        seed_extra_suppliers(conn)
    from accounting.access import ensure_access

    ensure_access(conn)
    return conn


def _is_empty(conn: sqlite3.Connection) -> bool:
    return conn.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"] == 0


def is_demo(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT value FROM meta WHERE key = 'demo'").fetchone()
    return row is not None and row["value"] == "1"

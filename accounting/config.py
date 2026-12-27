"""Display and storage settings for a single shop on this computer."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "حسابات أنس"
APP_TAGLINE = "نظام متكامل للفروع والمخزون والمبيعات"

# Change these labels if the shop uses another currency.
# Amounts are still stored with two decimal places.
CURRENCY_CODE = "USD"
CURRENCY_SYMBOL = "$"
JWT_EXPIRE_HOURS = 12

ROOT = Path(__file__).resolve().parent.parent


def database_path() -> Path:
    """Keep the books outside OneDrive so sync does not corrupt SQLite."""
    override = os.environ.get("ANAS_DB")
    if override:
        path = Path(override)
        path.parent.mkdir(parents=True, exist_ok=True)
        return path
    local = os.environ.get("LOCALAPPDATA")
    folder = Path(local) / "AnasAccounts" if local else ROOT / "data"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "anas_accounts.db"

"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_DB_PATH = BASE_DIR / "data" / "expenses.db"
DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{DEFAULT_DB_PATH.as_posix()}",
)

PAYMENT_METHODS: list[str] = [
    "Card",
    "Cash",
    "UPI",
    "Bank Transfer",
    "Digital Wallet",
    "Other",
]

DEFAULT_CATEGORIES: list[dict[str, str]] = [
    {"name": "Food & Dining", "kind": "expense", "color": "#EF4444"},
    {"name": "Groceries", "kind": "expense", "color": "#F97316"},
    {"name": "Transportation", "kind": "expense", "color": "#3B82F6"},
    {"name": "Housing & Rent", "kind": "expense", "color": "#8B5CF6"},
    {"name": "Utilities", "kind": "expense", "color": "#06B6D4"},
    {"name": "Entertainment", "kind": "expense", "color": "#EC4899"},
    {"name": "Shopping", "kind": "expense", "color": "#F59E0B"},
    {"name": "Health & Fitness", "kind": "expense", "color": "#10B981"},
    {"name": "Travel", "kind": "expense", "color": "#6366F1"},
    {"name": "Other Expense", "kind": "expense", "color": "#64748B"},
    {"name": "Salary", "kind": "income", "color": "#16A34A"},
    {"name": "Freelance", "kind": "income", "color": "#0EA5E9"},
    {"name": "Investments", "kind": "income", "color": "#14B8A6"},
    {"name": "Other Income", "kind": "income", "color": "#22C55E"},
]

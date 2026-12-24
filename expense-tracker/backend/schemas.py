"""Pydantic v2 request and response schemas."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TransactionKind = Literal["expense", "income"]
HEX_COLOR_PATTERN = r"^#[0-9A-Fa-f]{6}$"
MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


def _strip_text(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Value must not be blank.")
    return cleaned


class CategoryBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    kind: TransactionKind = "expense"
    color: str = Field(default="#64748B", pattern=HEX_COLOR_PATTERN)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_text(v)


class CategoryCreate(CategoryBase):
    pass


class CategoryRead(CategoryBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class TransactionBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=160)
    amount: float = Field(..., gt=0, description="Positive transaction amount")
    kind: TransactionKind = "expense"
    category_id: int = Field(..., gt=0)
    payment_method: str = Field(default="Card", min_length=1, max_length=40)
    transaction_date: date
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("title", "payment_method")
    @classmethod
    def validate_non_blank(cls, v: str) -> str:
        return _strip_text(v)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, v: float) -> float:
        rounded = round(v, 2)
        if rounded <= 0:
            raise ValueError("Amount must be greater than zero.")
        return rounded

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class TransactionCreate(TransactionBase):
    pass


class TransactionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    amount: float | None = Field(default=None, gt=0)
    kind: TransactionKind | None = None
    category_id: int | None = Field(default=None, gt=0)
    payment_method: str | None = Field(default=None, min_length=1, max_length=40)
    transaction_date: date | None = None
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("title", "payment_method")
    @classmethod
    def validate_optional_non_blank(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return _strip_text(v)

    @field_validator("amount")
    @classmethod
    def round_optional_amount(cls, v: float | None) -> float | None:
        if v is None:
            return None
        rounded = round(v, 2)
        if rounded <= 0:
            raise ValueError("Amount must be greater than zero.")
        return rounded

    @field_validator("notes")
    @classmethod
    def normalize_optional_notes(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    amount: float
    kind: TransactionKind
    category_id: int
    category_name: str
    category_color: str
    payment_method: str
    transaction_date: date
    notes: str | None
    created_at: datetime
    updated_at: datetime


class BudgetUpsert(BaseModel):
    category_id: int = Field(..., gt=0)
    month: str = Field(..., pattern=MONTH_PATTERN, description="Month in YYYY-MM format")
    monthly_limit: float = Field(..., gt=0)

    @field_validator("monthly_limit")
    @classmethod
    def round_limit(cls, v: float) -> float:
        rounded = round(v, 2)
        if rounded <= 0:
            raise ValueError("Monthly limit must be greater than zero.")
        return rounded


class BudgetStatus(BaseModel):
    id: int
    category_id: int
    category_name: str
    category_color: str
    month: str
    monthly_limit: float
    spent: float
    remaining: float
    percent_used: float
    is_over_budget: bool


class CategoryBreakdownItem(BaseModel):
    category_id: int
    category_name: str
    category_color: str
    total: float
    percentage: float
    count: int


class DailyTrendItem(BaseModel):
    date: date
    expense: float
    income: float


class AnalyticsSummary(BaseModel):
    start_date: date | None
    end_date: date | None
    total_expenses: float
    total_income: float
    net_balance: float
    transaction_count: int
    expense_count: int
    average_expense: float
    top_category: str | None
    top_category_amount: float
    category_breakdown: list[CategoryBreakdownItem]
    daily_trend: list[DailyTrendItem]

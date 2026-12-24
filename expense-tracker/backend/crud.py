"""Database CRUD operations, analytics aggregation, and CSV export."""

from __future__ import annotations

import calendar
import csv
import io
from collections import defaultdict
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.config import DEFAULT_CATEGORIES
from backend.models import Budget, Category, Transaction
from backend.schemas import (
    AnalyticsSummary,
    BudgetStatus,
    BudgetUpsert,
    CategoryBreakdownItem,
    CategoryCreate,
    DailyTrendItem,
    TransactionCreate,
    TransactionRead,
    TransactionUpdate,
)


def seed_default_categories(db: Session) -> None:
    """Insert default categories if they do not already exist."""
    existing_names = {
        name.lower() for name in db.scalars(select(Category.name)).all()
    }
    created = False
    for item in DEFAULT_CATEGORIES:
        if item["name"].lower() not in existing_names:
            db.add(
                Category(
                    name=item["name"],
                    kind=item["kind"],
                    color=item["color"],
                )
            )
            created = True
    if created:
        db.commit()


def _to_transaction_read(tx: Transaction) -> TransactionRead:
    return TransactionRead(
        id=tx.id,
        title=tx.title,
        amount=round(tx.amount, 2),
        kind=tx.kind,  # type: ignore[arg-type]
        category_id=tx.category_id,
        category_name=tx.category.name,
        category_color=tx.category.color,
        payment_method=tx.payment_method,
        transaction_date=tx.transaction_date,
        notes=tx.notes,
        created_at=tx.created_at,
        updated_at=tx.updated_at,
    )


def _month_date_bounds(month: str) -> tuple[date, date]:
    year_str, month_str = month.split("-")
    year_num, month_num = int(year_str), int(month_str)
    last_day = calendar.monthrange(year_num, month_num)[1]
    return date(year_num, month_num, 1), date(year_num, month_num, last_day)


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


def list_categories(db: Session, kind: str | None = None) -> list[Category]:
    stmt = select(Category).order_by(Category.kind.asc(), Category.name.asc())
    if kind:
        stmt = stmt.where(Category.kind == kind)
    return list(db.scalars(stmt).all())


def create_category(db: Session, payload: CategoryCreate) -> Category:
    existing = db.scalar(
        select(Category).where(func.lower(Category.name) == payload.name.lower())
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Category '{payload.name}' already exists.",
        )
    category = Category(name=payload.name, kind=payload.kind, color=payload.color)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def delete_category(db: Session, category_id: int) -> None:
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found.",
        )
    tx_count = db.scalar(
        select(func.count(Transaction.id)).where(Transaction.category_id == category_id)
    )
    if tx_count and tx_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a category that has existing transactions.",
        )
    db.delete(category)
    db.commit()


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


def _get_validated_category(db: Session, category_id: int, kind: str) -> Category:
    category = db.get(Category, category_id)
    if not category:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found.",
        )
    if category.kind != kind:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Category '{category.name}' is for '{category.kind}' transactions, "
                f"not '{kind}'."
            ),
        )
    return category


def _build_transaction_query(
    start_date: date | None = None,
    end_date: date | None = None,
    kind: str | None = None,
    category_id: int | None = None,
    payment_method: str | None = None,
    search: str | None = None,
):
    stmt = select(Transaction).options(joinedload(Transaction.category))
    if start_date:
        stmt = stmt.where(Transaction.transaction_date >= start_date)
    if end_date:
        stmt = stmt.where(Transaction.transaction_date <= end_date)
    if kind:
        stmt = stmt.where(Transaction.kind == kind)
    if category_id:
        stmt = stmt.where(Transaction.category_id == category_id)
    if payment_method:
        stmt = stmt.where(Transaction.payment_method == payment_method)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            Transaction.title.ilike(pattern) | Transaction.notes.ilike(pattern)
        )
    return stmt.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())


def list_transactions(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    kind: str | None = None,
    category_id: int | None = None,
    payment_method: str | None = None,
    search: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[TransactionRead]:
    stmt = _build_transaction_query(
        start_date=start_date,
        end_date=end_date,
        kind=kind,
        category_id=category_id,
        payment_method=payment_method,
        search=search,
    ).limit(limit).offset(offset)
    rows = db.scalars(stmt).all()
    return [_to_transaction_read(row) for row in rows]


def get_transaction(db: Session, transaction_id: int) -> TransactionRead:
    stmt = (
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.id == transaction_id)
    )
    tx = db.scalar(stmt)
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found.",
        )
    return _to_transaction_read(tx)


def create_transaction(db: Session, payload: TransactionCreate) -> TransactionRead:
    _get_validated_category(db, payload.category_id, payload.kind)
    tx = Transaction(
        title=payload.title,
        amount=payload.amount,
        kind=payload.kind,
        category_id=payload.category_id,
        payment_method=payload.payment_method,
        transaction_date=payload.transaction_date,
        notes=payload.notes,
    )
    db.add(tx)
    db.commit()
    return get_transaction(db, tx.id)


def update_transaction(
    db: Session,
    transaction_id: int,
    payload: TransactionUpdate,
) -> TransactionRead:
    tx = db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    new_kind = updates.get("kind", tx.kind)
    new_category_id = updates.get("category_id", tx.category_id)
    _get_validated_category(db, new_category_id, new_kind)

    for field, value in updates.items():
        setattr(tx, field, value)

    db.commit()
    return get_transaction(db, tx.id)


def delete_transaction(db: Session, transaction_id: int) -> None:
    tx = db.get(Transaction, transaction_id)
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found.",
        )
    db.delete(tx)
    db.commit()


def export_transactions_csv(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
    kind: str | None = None,
    category_id: int | None = None,
    payment_method: str | None = None,
    search: str | None = None,
) -> str:
    stmt = _build_transaction_query(
        start_date=start_date,
        end_date=end_date,
        kind=kind,
        category_id=category_id,
        payment_method=payment_method,
        search=search,
    )
    rows = db.scalars(stmt).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["ID", "Date", "Title", "Type", "Category", "Amount", "Payment Method", "Notes"]
    )
    for tx in rows:
        writer.writerow(
            [
                tx.id,
                tx.transaction_date.isoformat(),
                tx.title,
                tx.kind,
                tx.category.name,
                f"{tx.amount:.2f}",
                tx.payment_method,
                tx.notes or "",
            ]
        )
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------


def list_budgets(db: Session, month: str) -> list[BudgetStatus]:
    start, end = _month_date_bounds(month)
    stmt = (
        select(Budget)
        .options(joinedload(Budget.category))
        .where(Budget.month == month)
        .order_by(Budget.category_id.asc())
    )
    budgets = list(db.scalars(stmt).all())
    if not budgets:
        return []

    spent_rows = db.execute(
        select(Transaction.category_id, func.coalesce(func.sum(Transaction.amount), 0.0))
        .where(
            Transaction.kind == "expense",
            Transaction.transaction_date >= start,
            Transaction.transaction_date <= end,
        )
        .group_by(Transaction.category_id)
    ).all()
    spent_map = {cat_id: float(total) for cat_id, total in spent_rows}

    results: list[BudgetStatus] = []
    for budget in budgets:
        spent = round(spent_map.get(budget.category_id, 0.0), 2)
        limit = round(budget.monthly_limit, 2)
        remaining = round(limit - spent, 2)
        pct = round((spent / limit) * 100, 1) if limit > 0 else 0.0
        results.append(
            BudgetStatus(
                id=budget.id,
                category_id=budget.category_id,
                category_name=budget.category.name,
                category_color=budget.category.color,
                month=budget.month,
                monthly_limit=limit,
                spent=spent,
                remaining=remaining,
                percent_used=pct,
                is_over_budget=spent > limit,
            )
        )
    results.sort(key=lambda b: b.category_name.lower())
    return results


def upsert_budget(db: Session, payload: BudgetUpsert) -> BudgetStatus:
    _get_validated_category(db, payload.category_id, "expense")
    budget = db.scalar(
        select(Budget).where(
            Budget.category_id == payload.category_id,
            Budget.month == payload.month,
        )
    )
    if budget:
        budget.monthly_limit = payload.monthly_limit
    else:
        budget = Budget(
            category_id=payload.category_id,
            month=payload.month,
            monthly_limit=payload.monthly_limit,
        )
        db.add(budget)
    db.commit()

    statuses = list_budgets(db, payload.month)
    for item in statuses:
        if item.category_id == payload.category_id:
            return item
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Failed to retrieve saved budget.",
    )


def delete_budget(db: Session, budget_id: int) -> None:
    budget = db.get(Budget, budget_id)
    if not budget:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Budget not found.",
        )
    db.delete(budget)
    db.commit()


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


def get_analytics_summary(
    db: Session,
    start_date: date | None = None,
    end_date: date | None = None,
) -> AnalyticsSummary:
    stmt = select(Transaction).options(joinedload(Transaction.category))
    if start_date:
        stmt = stmt.where(Transaction.transaction_date >= start_date)
    if end_date:
        stmt = stmt.where(Transaction.transaction_date <= end_date)

    rows = list(db.scalars(stmt).all())

    total_expenses = 0.0
    total_income = 0.0
    expense_count = 0
    cat_totals: dict[int, dict[str, object]] = {}
    daily_totals: dict[date, dict[str, float]] = defaultdict(
        lambda: {"expense": 0.0, "income": 0.0}
    )

    for tx in rows:
        if tx.kind == "expense":
            total_expenses += tx.amount
            expense_count += 1
            entry = cat_totals.setdefault(
                tx.category_id,
                {
                    "name": tx.category.name,
                    "color": tx.category.color,
                    "total": 0.0,
                    "count": 0,
                },
            )
            entry["total"] = float(entry["total"]) + tx.amount
            entry["count"] = int(entry["count"]) + 1
            daily_totals[tx.transaction_date]["expense"] += tx.amount
        else:
            total_income += tx.amount
            daily_totals[tx.transaction_date]["income"] += tx.amount

    breakdown: list[CategoryBreakdownItem] = []
    for cat_id, info in cat_totals.items():
        cat_total = round(float(info["total"]), 2)
        pct = round((cat_total / total_expenses) * 100, 1) if total_expenses > 0 else 0.0
        breakdown.append(
            CategoryBreakdownItem(
                category_id=cat_id,
                category_name=str(info["name"]),
                category_color=str(info["color"]),
                total=cat_total,
                percentage=pct,
                count=int(info["count"]),
            )
        )
    breakdown.sort(key=lambda item: item.total, reverse=True)

    daily_trend = [
        DailyTrendItem(
            date=day,
            expense=round(vals["expense"], 2),
            income=round(vals["income"], 2),
        )
        for day, vals in sorted(daily_totals.items(), key=lambda pair: pair[0])
    ]

    top_category = breakdown[0].category_name if breakdown else None
    top_category_amount = breakdown[0].total if breakdown else 0.0
    average_expense = (
        round(total_expenses / expense_count, 2) if expense_count > 0 else 0.0
    )

    return AnalyticsSummary(
        start_date=start_date,
        end_date=end_date,
        total_expenses=round(total_expenses, 2),
        total_income=round(total_income, 2),
        net_balance=round(total_income - total_expenses, 2),
        transaction_count=len(rows),
        expense_count=expense_count,
        average_expense=average_expense,
        top_category=top_category,
        top_category_amount=top_category_amount,
        category_breakdown=breakdown,
        daily_trend=daily_trend,
    )

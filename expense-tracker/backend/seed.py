"""Seed the SQLite database with realistic sample transactions and budgets.

Run with:
    python -m backend.seed
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select

from backend import crud
from backend.database import Base, SessionLocal, engine
from backend.models import Category, Transaction
from backend.schemas import BudgetUpsert


def seed_sample_data() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        crud.seed_default_categories(db)

        existing_count = db.scalar(select(func.count(Transaction.id))) or 0
        if existing_count > 0:
            print(
                f"Database already contains {existing_count} transactions; skipping sample seed."
            )
            return

        categories = {cat.name: cat.id for cat in db.scalars(select(Category)).all()}
        today = date.today()
        month_start = today.replace(day=1)

        def clamped_day(days_ago: int) -> date:
            candidate = today - timedelta(days=days_ago)
            return candidate if candidate >= month_start else month_start

        sample_transactions = [
            ("Monthly Salary", 4800.00, "income", "Salary", "Bank Transfer", month_start, "Main paycheck"),
            ("UI Consulting Gig", 650.00, "income", "Freelance", "Bank Transfer", clamped_day(5), "Landing page review"),
            ("Apartment Rent", 1450.00, "expense", "Housing & Rent", "Bank Transfer", month_start, "Monthly rent"),
            ("Weekly Groceries", 118.45, "expense", "Groceries", "Card", clamped_day(1), "Fresh produce and pantry"),
            ("Supermarket Run", 86.20, "expense", "Groceries", "Card", clamped_day(7), "Household essentials"),
            ("Coffee & Pastry", 12.75, "expense", "Food & Dining", "Digital Wallet", clamped_day(0), "Morning latte"),
            ("Dinner with Friends", 68.50, "expense", "Food & Dining", "Card", clamped_day(3), "Neighborhood bistro"),
            ("Lunch Bowl", 16.40, "expense", "Food & Dining", "UPI", clamped_day(4), "Workday lunch"),
            ("Metro Pass", 45.00, "expense", "Transportation", "Card", clamped_day(6), "Commuter reload"),
            ("Ride Share", 24.80, "expense", "Transportation", "Digital Wallet", clamped_day(2), "Evening trip home"),
            ("Electricity Bill", 74.30, "expense", "Utilities", "Bank Transfer", clamped_day(8), "Monthly power bill"),
            ("Fiber Internet", 55.00, "expense", "Utilities", "Bank Transfer", clamped_day(9), "Home broadband"),
            ("Streaming Bundle", 21.99, "expense", "Entertainment", "Card", clamped_day(10), "Movies and music"),
            ("Cinema Tickets", 32.00, "expense", "Entertainment", "Card", clamped_day(4), "Weekend movie"),
            ("Running Shoes", 129.99, "expense", "Shopping", "Card", clamped_day(11), "Athletic wear"),
            ("Gym Membership", 49.00, "expense", "Health & Fitness", "Card", month_start, "Monthly fitness club"),
            ("Pharmacy Pickup", 23.60, "expense", "Health & Fitness", "Cash", clamped_day(2), "Vitamins and OTC"),
        ]

        for title, amount, kind, cat_name, method, tx_date, notes in sample_transactions:
            db.add(
                Transaction(
                    title=title,
                    amount=amount,
                    kind=kind,
                    category_id=categories[cat_name],
                    payment_method=method,
                    transaction_date=tx_date,
                    notes=notes,
                )
            )
        db.commit()

        current_month = today.strftime("%Y-%m")
        sample_budgets = [
            ("Food & Dining", 250.00),
            ("Groceries", 350.00),
            ("Transportation", 120.00),
            ("Entertainment", 100.00),
            ("Shopping", 200.00),
        ]
        for cat_name, limit in sample_budgets:
            crud.upsert_budget(
                db,
                BudgetUpsert(
                    category_id=categories[cat_name],
                    month=current_month,
                    monthly_limit=limit,
                ),
            )

        print(
            f"Seeded {len(sample_transactions)} sample transactions "
            f"and {len(sample_budgets)} budgets for {current_month}."
        )


if __name__ == "__main__":
    seed_sample_data()

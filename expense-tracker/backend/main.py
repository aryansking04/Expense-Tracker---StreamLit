"""FastAPI application entrypoint and REST API routes."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend import crud
from backend.config import PAYMENT_METHODS
from backend.database import Base, SessionLocal, engine, get_db
from backend.schemas import (
    AnalyticsSummary,
    BudgetStatus,
    BudgetUpsert,
    CategoryCreate,
    CategoryRead,
    MONTH_PATTERN,
    TransactionCreate,
    TransactionKind,
    TransactionRead,
    TransactionUpdate,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create database tables and seed default categories on startup."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        crud.seed_default_categories(db)
    yield


app = FastAPI(
    title="Expense Tracker API",
    description="REST API for managing expenses, income, categories, budgets, and analytics.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/meta", tags=["Meta"])
def get_metadata() -> dict[str, list[str]]:
    return {"payment_methods": PAYMENT_METHODS}


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


@app.get("/api/v1/categories", response_model=list[CategoryRead], tags=["Categories"])
def list_categories(
    kind: TransactionKind | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[CategoryRead]:
    return crud.list_categories(db, kind=kind)


@app.post(
    "/api/v1/categories",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Categories"],
)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
) -> CategoryRead:
    return crud.create_category(db, payload)


@app.delete(
    "/api/v1/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Categories"],
)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
) -> Response:
    crud.delete_category(db, category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


@app.get(
    "/api/v1/transactions/export",
    tags=["Transactions"],
)
def export_transactions(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    kind: TransactionKind | None = Query(default=None),
    category_id: int | None = Query(default=None, gt=0),
    payment_method: str | None = Query(default=None),
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    csv_data = crud.export_transactions_csv(
        db,
        start_date=start_date,
        end_date=end_date,
        kind=kind,
        category_id=category_id,
        payment_method=payment_method,
        search=search,
    )
    return StreamingResponse(
        iter([csv_data]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="expenses.csv"'},
    )


@app.get(
    "/api/v1/transactions",
    response_model=list[TransactionRead],
    tags=["Transactions"],
)
def list_transactions(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    kind: TransactionKind | None = Query(default=None),
    category_id: int | None = Query(default=None, gt=0),
    payment_method: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[TransactionRead]:
    return crud.list_transactions(
        db,
        start_date=start_date,
        end_date=end_date,
        kind=kind,
        category_id=category_id,
        payment_method=payment_method,
        search=search,
        limit=limit,
        offset=offset,
    )


@app.get(
    "/api/v1/transactions/{transaction_id}",
    response_model=TransactionRead,
    tags=["Transactions"],
)
def get_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
) -> TransactionRead:
    return crud.get_transaction(db, transaction_id)


@app.post(
    "/api/v1/transactions",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Transactions"],
)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
) -> TransactionRead:
    return crud.create_transaction(db, payload)


@app.put(
    "/api/v1/transactions/{transaction_id}",
    response_model=TransactionRead,
    tags=["Transactions"],
)
def update_transaction(
    transaction_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
) -> TransactionRead:
    return crud.update_transaction(db, transaction_id, payload)


@app.delete(
    "/api/v1/transactions/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Transactions"],
)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
) -> Response:
    crud.delete_transaction(db, transaction_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Budgets
# ---------------------------------------------------------------------------


@app.get("/api/v1/budgets", response_model=list[BudgetStatus], tags=["Budgets"])
def list_budgets(
    month: str = Query(..., pattern=MONTH_PATTERN, description="Month in YYYY-MM format"),
    db: Session = Depends(get_db),
) -> list[BudgetStatus]:
    return crud.list_budgets(db, month)


@app.put("/api/v1/budgets", response_model=BudgetStatus, tags=["Budgets"])
def upsert_budget(
    payload: BudgetUpsert,
    db: Session = Depends(get_db),
) -> BudgetStatus:
    return crud.upsert_budget(db, payload)


@app.delete(
    "/api/v1/budgets/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Budgets"],
)
def delete_budget(
    budget_id: int,
    db: Session = Depends(get_db),
) -> Response:
    crud.delete_budget(db, budget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


@app.get(
    "/api/v1/analytics/summary",
    response_model=AnalyticsSummary,
    tags=["Analytics"],
)
def get_analytics_summary(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> AnalyticsSummary:
    return crud.get_analytics_summary(db, start_date=start_date, end_date=end_date)

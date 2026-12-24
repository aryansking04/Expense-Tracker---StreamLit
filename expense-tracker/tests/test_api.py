"""End-to-end API tests for the FastAPI Expense Tracker backend."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend import crud
from backend.database import Base, get_db
from backend.main import app


@pytest.fixture()
def client(tmp_path) -> Generator[TestClient, None, None]:
    db_file = tmp_path / "test_expenses.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fk(dbapi_conn, _record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
        class_=Session,
    )
    Base.metadata.create_all(bind=test_engine)
    with TestingSessionLocal() as db:
        crud.seed_default_categories(db)

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


def _category_id(client: TestClient, name: str) -> int:
    categories = client.get("/api/v1/categories").json()
    for cat in categories:
        if cat["name"] == name:
            return cat["id"]
    raise AssertionError(f"Category {name!r} not found")


def test_health_and_default_categories(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    cats = client.get("/api/v1/categories")
    assert cats.status_code == 200
    names = {c["name"] for c in cats.json()}
    assert "Food & Dining" in names
    assert "Salary" in names


def test_create_read_update_delete_transaction(client: TestClient) -> None:
    food_id = _category_id(client, "Food & Dining")
    today = date.today().isoformat()

    created = client.post(
        "/api/v1/transactions",
        json={
            "title": "Team Lunch",
            "amount": 42.50,
            "kind": "expense",
            "category_id": food_id,
            "payment_method": "Card",
            "transaction_date": today,
            "notes": "Burgers",
        },
    )
    assert created.status_code == 201
    tx = created.json()
    assert tx["title"] == "Team Lunch"
    assert tx["category_name"] == "Food & Dining"
    tx_id = tx["id"]

    fetched = client.get(f"/api/v1/transactions/{tx_id}")
    assert fetched.status_code == 200
    assert fetched.json()["amount"] == 42.50

    updated = client.put(
        f"/api/v1/transactions/{tx_id}",
        json={"title": "Team Lunch (Updated)", "amount": 49.99},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Team Lunch (Updated)"
    assert updated.json()["amount"] == 49.99

    deleted = client.delete(f"/api/v1/transactions/{tx_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/transactions/{tx_id}").status_code == 404


def test_rejects_mismatched_category_kind(client: TestClient) -> None:
    salary_id = _category_id(client, "Salary")
    resp = client.post(
        "/api/v1/transactions",
        json={
            "title": "Invalid Expense",
            "amount": 20.0,
            "kind": "expense",
            "category_id": salary_id,
            "payment_method": "Card",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert resp.status_code == 400


def test_category_lifecycle_and_delete_protection(client: TestClient) -> None:
    created = client.post(
        "/api/v1/categories",
        json={"name": "Subscriptions", "kind": "expense", "color": "#112233"},
    )
    assert created.status_code == 201
    cat_id = created.json()["id"]

    duplicate = client.post(
        "/api/v1/categories",
        json={"name": "subscriptions", "kind": "expense", "color": "#112233"},
    )
    assert duplicate.status_code == 409

    tx = client.post(
        "/api/v1/transactions",
        json={
            "title": "Cloud Storage",
            "amount": 9.99,
            "kind": "expense",
            "category_id": cat_id,
            "payment_method": "Card",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert tx.status_code == 201

    blocked = client.delete(f"/api/v1/categories/{cat_id}")
    assert blocked.status_code == 409

    client.delete(f"/api/v1/transactions/{tx.json()['id']}")
    assert client.delete(f"/api/v1/categories/{cat_id}").status_code == 204


def test_budgets_analytics_and_csv_export(client: TestClient) -> None:
    food_id = _category_id(client, "Food & Dining")
    salary_id = _category_id(client, "Salary")
    today = date.today()
    month = today.strftime("%Y-%m")

    client.post(
        "/api/v1/transactions",
        json={
            "title": "Paycheck",
            "amount": 3000.00,
            "kind": "income",
            "category_id": salary_id,
            "payment_method": "Bank Transfer",
            "transaction_date": today.isoformat(),
        },
    )
    client.post(
        "/api/v1/transactions",
        json={
            "title": "Dinner",
            "amount": 120.00,
            "kind": "expense",
            "category_id": food_id,
            "payment_method": "Card",
            "transaction_date": today.isoformat(),
        },
    )

    budget_resp = client.put(
        "/api/v1/budgets",
        json={"category_id": food_id, "month": month, "monthly_limit": 100.00},
    )
    assert budget_resp.status_code == 200
    budget = budget_resp.json()
    assert budget["spent"] == 120.00
    assert budget["remaining"] == -20.00
    assert budget["is_over_budget"] is True
    assert budget["percent_used"] == 120.0

    summary_resp = client.get("/api/v1/analytics/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_income"] == 3000.00
    assert summary["total_expenses"] == 120.00
    assert summary["net_balance"] == 2880.00
    assert summary["top_category"] == "Food & Dining"
    assert len(summary["category_breakdown"]) == 1

    csv_resp = client.get("/api/v1/transactions/export", params={"search": "Dinner"})
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Dinner" in csv_resp.text
    assert "Paycheck" not in csv_resp.text

"""HTTP client wrapper for communicating with the FastAPI backend."""

from __future__ import annotations

import os
from datetime import date
from typing import Any

import requests


class ApiError(RuntimeError):
    """Raised when the FastAPI backend returns an error or is unreachable."""


class ExpenseApiClient:
    """Thin REST client around the Expense Tracker FastAPI endpoints."""

    def __init__(self, base_url: str | None = None, timeout: int = 10) -> None:
        self.base_url = (
            base_url or os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
        ).rstrip("/")
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> requests.Response:
        url = f"{self.base_url}{path}"
        cleaned_params = (
            {k: v for k, v in params.items() if v is not None and v != ""}
            if params
            else None
        )
        try:
            response = requests.request(
                method,
                url,
                params=cleaned_params,
                json=json,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise ApiError(
                f"Unable to reach FastAPI backend at {self.base_url}. "
                "Start it with: uvicorn backend.main:app --reload --port 8000"
            ) from exc

        if response.status_code >= 400:
            detail = self._extract_error_detail(response)
            raise ApiError(detail)
        return response

    @staticmethod
    def _extract_error_detail(response: requests.Response) -> str:
        try:
            payload = response.json()
            if isinstance(payload, dict) and "detail" in payload:
                return str(payload["detail"])
        except ValueError:
            pass
        return f"Request failed ({response.status_code}): {response.text}"

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health").json()

    def get_metadata(self) -> dict[str, list[str]]:
        return self._request("GET", "/api/v1/meta").json()

    # Categories
    def list_categories(self, kind: str | None = None) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/categories", params={"kind": kind}).json()

    def create_category(self, name: str, kind: str, color: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/categories",
            json={"name": name, "kind": kind, "color": color},
        ).json()

    def delete_category(self, category_id: int) -> None:
        self._request("DELETE", f"/api/v1/categories/{category_id}")

    # Transactions
    def list_transactions(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        kind: str | None = None,
        category_id: int | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        params = {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "kind": kind,
            "category_id": category_id,
            "payment_method": payment_method,
            "search": search,
            "limit": limit,
        }
        return self._request("GET", "/api/v1/transactions", params=params).json()

    def create_transaction(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/api/v1/transactions", json=payload).json()

    def update_transaction(
        self,
        transaction_id: int,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        return self._request(
            "PUT",
            f"/api/v1/transactions/{transaction_id}",
            json=payload,
        ).json()

    def delete_transaction(self, transaction_id: int) -> None:
        self._request("DELETE", f"/api/v1/transactions/{transaction_id}")

    def export_transactions_csv(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        kind: str | None = None,
        category_id: int | None = None,
        payment_method: str | None = None,
        search: str | None = None,
    ) -> bytes:
        params = {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "kind": kind,
            "category_id": category_id,
            "payment_method": payment_method,
            "search": search,
        }
        return self._request("GET", "/api/v1/transactions/export", params=params).content

    # Budgets
    def list_budgets(self, month: str) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/budgets", params={"month": month}).json()

    def upsert_budget(
        self,
        category_id: int,
        month: str,
        monthly_limit: float,
    ) -> dict[str, Any]:
        return self._request(
            "PUT",
            "/api/v1/budgets",
            json={
                "category_id": category_id,
                "month": month,
                "monthly_limit": monthly_limit,
            },
        ).json()

    def delete_budget(self, budget_id: int) -> None:
        self._request("DELETE", f"/api/v1/budgets/{budget_id}")

    # Analytics
    def get_analytics_summary(
        self,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        params = {
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        }
        return self._request("GET", "/api/v1/analytics/summary", params=params).json()

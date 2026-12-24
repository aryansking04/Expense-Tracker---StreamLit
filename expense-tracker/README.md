# Expense Tracker (FastAPI + Streamlit + SQLite)

A full-stack personal expense tracker built with a **FastAPI** REST backend, **SQLite** database (via SQLAlchemy ORM), and an interactive **Streamlit** dashboard powered by **Plotly**.

## Features

- **Full CRUD for Expenses & Income**: Add, view, search, filter, edit, and delete transactions.
- **Categories & Payment Methods**: Organized with customizable categories (with colors) and payment methods.
- **Monthly Budgets**: Set monthly spending limits per category and track progress with status indicators.
- **Interactive Analytics Dashboard**:
  - KPI summary cards (total expenses, total income, net balance, transaction count, top category).
  - Spending by category donut chart.
  - Daily spending trend chart.
  - Budget vs. actual comparison chart.
- **CSV Export**: Download filtered transactions as CSV directly from the backend API.
- **Sample Data Seeder**: Populate realistic sample transactions with one command for quick exploration.
- **Automated API Tests**: Pytest suite covering CRUD, filtering, budgets, analytics, and CSV export.

## Project Structure

```text
expense-tracker/
├── backend/
│   ├── __init__.py
│   ├── config.py        # App settings and database path
│   ├── database.py      # SQLAlchemy engine, session, Base
│   ├── models.py        # SQLite ORM models (Category, Expense, Budget)
│   ├── schemas.py       # Pydantic request/response schemas
│   ├── crud.py          # Database queries and analytics logic
│   ├── seed.py          # Optional sample data loader
│   └── main.py          # FastAPI app and REST endpoints
├── frontend/
│   ├── __init__.py
│   ├── api_client.py    # HTTP client wrapper for FastAPI
│   └── app.py           # Streamlit dashboard UI
├── tests/
│   ├── __init__.py
│   └── test_api.py      # Pytest API test suite
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Quick Start

### 1. Create a virtual environment and install dependencies

```bash
python -m venv .venv
```

On Windows (PowerShell):
```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS / Linux:
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. (Optional) Load sample data

```bash
python -m backend.seed
```

### 3. Run the FastAPI backend

```bash
uvicorn backend.main:app --reload --port 8000
```

Interactive API docs will be available at:
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

### 4. Run the Streamlit frontend

In a separate terminal (with the virtual environment activated):

```bash
streamlit run frontend/app.py
```

The dashboard opens at http://localhost:8501.

## Running Tests

```bash
pytest -v
```

## Configuration

Copy `.env.example` to `.env` if you want to override defaults:

| Variable | Default | Description |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./data/expenses.db` | SQLAlchemy database URL |
| `API_BASE_URL` | `http://127.0.0.1:8000` | Backend URL used by Streamlit |
| `CURRENCY_SYMBOL` | `$` | Currency symbol shown in the UI |

## Key API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service health check |
| `GET` | `/api/v1/categories` | List all categories |
| `POST` | `/api/v1/categories` | Create a new category |
| `DELETE` | `/api/v1/categories/{id}` | Delete an unused category |
| `GET` | `/api/v1/transactions` | List/filter transactions (search, date, type, category) |
| `POST` | `/api/v1/transactions` | Create a transaction |
| `PUT` | `/api/v1/transactions/{id}` | Update a transaction |
| `DELETE` | `/api/v1/transactions/{id}` | Delete a transaction |
| `GET` | `/api/v1/transactions/export` | Export filtered transactions as CSV |
| `GET` | `/api/v1/budgets` | List monthly budgets with actual spend |
| `PUT` | `/api/v1/budgets` | Create or update a category's monthly budget |
| `DELETE` | `/api/v1/budgets/{id}` | Delete a budget |
| `GET` | `/api/v1/analytics/summary` | KPI summary, category breakdown, and daily trend |

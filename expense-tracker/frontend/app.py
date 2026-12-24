"""Streamlit dashboard for the Expense Tracker application."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.api_client import ApiError, ExpenseApiClient

load_dotenv(PROJECT_ROOT / ".env")

CURRENCY = os.getenv("CURRENCY_SYMBOL", "$")
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="Expense Tracker",
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="expanded",
)

client = ExpenseApiClient(base_url=API_BASE_URL)


def fmt_money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}{CURRENCY}{abs(value):,.2f}"


def current_month_bounds() -> tuple[date, date]:
    today = date.today()
    return today.replace(day=1), today


def date_range_selector(key_prefix: str) -> tuple[date | None, date | None]:
    preset = st.selectbox(
        "Date Range",
        ["This Month", "Last 30 Days", "Last 90 Days", "All Time", "Custom"],
        key=f"{key_prefix}_preset",
    )
    today = date.today()
    if preset == "This Month":
        return current_month_bounds()
    if preset == "Last 30 Days":
        return today - timedelta(days=29), today
    if preset == "Last 90 Days":
        return today - timedelta(days=89), today
    if preset == "All Time":
        return None, None

    col1, col2 = st.columns(2)
    with col1:
        start = st.date_input(
            "Start Date",
            value=today.replace(day=1),
            key=f"{key_prefix}_start",
        )
    with col2:
        end = st.date_input(
            "End Date",
            value=today,
            key=f"{key_prefix}_end",
        )
    if start > end:
        st.warning("Start date is after end date; showing results up to end date.")
        return end, end
    return start, end


def render_dashboard(categories: list[dict[str, Any]]) -> None:
    st.title("Expense Tracker Dashboard")
    start_date, end_date = date_range_selector("dash")

    summary = client.get_analytics_summary(start_date=start_date, end_date=end_date)
    recent = client.list_transactions(start_date=start_date, end_date=end_date, limit=10)
    current_month = date.today().strftime("%Y-%m")
    budgets = client.list_budgets(current_month)

    col1, col2, col3, col4 = st.columns([1, 1, 1, 1.45])
    col1.metric("Total Expenses", fmt_money(summary["total_expenses"]))
    col2.metric("Total Income", fmt_money(summary["total_income"]))
    savings_delta = (
        f"{(summary['net_balance'] / summary['total_income']) * 100:.1f}% saved"
        if summary["total_income"] > 0
        else None
    )
    col3.metric(
        "Net Balance",
        fmt_money(summary["net_balance"]),
        delta=savings_delta,
        delta_color="normal",
    )
    top_cat = summary["top_category"] or "—"
    top_amt = fmt_money(summary["top_category_amount"]) if summary["top_category"] else "No expenses"
    col4.metric("Top Category", top_cat, delta=top_amt, delta_color="off")

    st.caption(
        f"Showing {summary['transaction_count']} transactions "
        f"({summary['expense_count']} expenses · Avg expense {fmt_money(summary['average_expense'])})"
    )

    if summary["transaction_count"] == 0:
        st.info(
            "No transactions found for the selected period. "
            "Add a transaction using **Add Transaction** in the sidebar, "
            "or run `python -m backend.seed` to load sample data."
        )
        return

    chart_left, chart_right = st.columns(2)

    with chart_left:
        st.subheader("Spending by Category")
        breakdown = summary["category_breakdown"]
        if breakdown:
            df_cat = pd.DataFrame(breakdown)
            fig_pie = px.pie(
                df_cat,
                values="total",
                names="category_name",
                hole=0.48,
                color="category_name",
                color_discrete_map={
                    row["category_name"]: row["category_color"] for row in breakdown
                },
            )
            fig_pie.update_traces(textposition="inside", textinfo="percent")
            fig_pie.update_layout(
                margin=dict(t=10, b=10, l=10, r=10),
                uniformtext=dict(minsize=11, mode="hide"),
                legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5),
            )
            st.plotly_chart(fig_pie, width="stretch")
        else:
            st.info("No expense records in this date range.")

    with chart_right:
        st.subheader("Daily Cash Flow Trend")
        trend = summary["daily_trend"]
        if trend:
            df_trend = pd.DataFrame(trend)
            fig_trend = go.Figure()
            fig_trend.add_trace(
                go.Bar(
                    x=df_trend["date"],
                    y=df_trend["expense"],
                    name="Expenses",
                    marker_color="#EF4444",
                )
            )
            fig_trend.add_trace(
                go.Bar(
                    x=df_trend["date"],
                    y=df_trend["income"],
                    name="Income",
                    marker_color="#16A34A",
                )
            )
            fig_trend.update_layout(
                barmode="group",
                margin=dict(t=10, b=10, l=10, r=10),
                xaxis_title="Date",
                yaxis_title=f"Amount ({CURRENCY})",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_trend, width="stretch")
        else:
            st.info("No daily trend data available.")

    if budgets:
        st.subheader(f"Budget Progress ({current_month})")
        df_budget = pd.DataFrame(budgets)
        fig_budget = go.Figure()
        fig_budget.add_trace(
            go.Bar(
                name="Spent",
                x=df_budget["category_name"],
                y=df_budget["spent"],
                marker_color=[
                    "#DC2626" if over else "#3B82F6"
                    for over in df_budget["is_over_budget"]
                ],
            )
        )
        fig_budget.add_trace(
            go.Bar(
                name="Monthly Limit",
                x=df_budget["category_name"],
                y=df_budget["monthly_limit"],
                marker_color="#CBD5E1",
            )
        )
        fig_budget.update_layout(
            barmode="group",
            margin=dict(t=10, b=10, l=10, r=10),
            yaxis_title=f"Amount ({CURRENCY})",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_budget, width="stretch")

    st.subheader("Recent Transactions")
    if recent:
        df_recent = pd.DataFrame(recent)[
            ["transaction_date", "title", "kind", "category_name", "amount", "payment_method"]
        ]
        df_recent.columns = ["Date", "Title", "Type", "Category", "Amount", "Payment Method"]
        df_recent["Amount"] = df_recent["Amount"].map(fmt_money)
        st.dataframe(df_recent, width="stretch", hide_index=True)

    _ = categories  # kept in signature for consistent page rendering


def render_add_transaction(
    categories: list[dict[str, Any]],
    payment_methods: list[str],
) -> None:
    st.title("Add Transaction")

    kind = st.radio(
        "Transaction Type",
        options=["expense", "income"],
        format_func=lambda v: "Expense" if v == "expense" else "Income",
        horizontal=True,
    )

    filtered_categories = [c for c in categories if c["kind"] == kind]
    if not filtered_categories:
        st.warning(f"No {kind} categories exist yet. Create one in **Categories** first.")
        return

    category_options = {c["name"]: c["id"] for c in filtered_categories}

    with st.form("add_transaction_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            title = st.text_input("Title *", placeholder="e.g., Coffee, Grocery run, Salary")
            amount = st.number_input(
                f"Amount ({CURRENCY}) *",
                min_value=0.01,
                value=10.00,
                step=1.00,
                format="%.2f",
            )
            category_name = st.selectbox("Category *", list(category_options.keys()))
        with col2:
            tx_date = st.date_input("Date *", value=date.today())
            payment_method = st.selectbox("Payment Method *", payment_methods)
            notes = st.text_area("Notes (optional)", placeholder="Add receipt details or context...")

        submitted = st.form_submit_button("Save Transaction", type="primary", width="stretch")
        if submitted:
            if not title.strip():
                st.error("Please enter a transaction title.")
                return
            try:
                created = client.create_transaction(
                    {
                        "title": title.strip(),
                        "amount": float(amount),
                        "kind": kind,
                        "category_id": category_options[category_name],
                        "payment_method": payment_method,
                        "transaction_date": tx_date.isoformat(),
                        "notes": notes.strip() or None,
                    }
                )
                st.success(
                    f"Saved {created['kind']}: **{created['title']}** "
                    f"({fmt_money(created['amount'])}) on {created['transaction_date']}."
                )
            except ApiError as exc:
                st.error(str(exc))


def render_transactions(
    categories: list[dict[str, Any]],
    payment_methods: list[str],
) -> None:
    st.title("Transactions")

    start_date, end_date = date_range_selector("tx")

    f1, f2 = st.columns(2)
    with f1:
        kind_choice = st.selectbox("Type", ["All", "expense", "income"], key="tx_kind")
        kind_filter = None if kind_choice == "All" else kind_choice
    with f2:
        cat_choices = {"All": None}
        for cat in categories:
            if kind_filter is None or cat["kind"] == kind_filter:
                cat_choices[f"{cat['name']} ({cat['kind']})"] = cat["id"]
        selected_cat_label = st.selectbox("Category", list(cat_choices.keys()), key="tx_cat")
        category_id = cat_choices[selected_cat_label]
    f3, f4 = st.columns(2)
    with f3:
        pm_choice = st.selectbox("Payment Method", ["All", *payment_methods], key="tx_pm")
        payment_method = None if pm_choice == "All" else pm_choice
    with f4:
        search = st.text_input("Search", placeholder="Title or notes...", key="tx_search")

    transactions = client.list_transactions(
        start_date=start_date,
        end_date=end_date,
        kind=kind_filter,
        category_id=category_id,
        payment_method=payment_method,
        search=search or None,
        limit=500,
    )

    col_count, col_export = st.columns([3, 1])
    with col_count:
        st.caption(f"{len(transactions)} matching transaction(s)")
    with col_export:
        if transactions:
            csv_bytes = client.export_transactions_csv(
                start_date=start_date,
                end_date=end_date,
                kind=kind_filter,
                category_id=category_id,
                payment_method=payment_method,
                search=search or None,
            )
            st.download_button(
                label="Export CSV",
                data=csv_bytes,
                file_name="expenses.csv",
                mime="text/csv",
                width="stretch",
            )

    if not transactions:
        st.info("No transactions match the current filters.")
        return

    df = pd.DataFrame(transactions)[
        [
            "id",
            "transaction_date",
            "title",
            "kind",
            "category_name",
            "amount",
            "payment_method",
            "notes",
        ]
    ]
    df.columns = ["ID", "Date", "Title", "Type", "Category", "Amount", "Payment Method", "Notes"]
    df["Notes"] = df["Notes"].fillna("")
    st.dataframe(
        df.style.format({"Amount": lambda v: fmt_money(float(v))}),
        width="stretch",
        hide_index=True,
    )

    st.divider()
    st.subheader("Edit or Delete Transaction")

    tx_map = {
        f"#{t['id']} | {t['transaction_date']} | {t['title']} ({fmt_money(t['amount'])})": t
        for t in transactions
    }
    selected_label = st.selectbox("Select Transaction", list(tx_map.keys()))
    selected_tx = tx_map[selected_label]

    edit_kind = selected_tx["kind"]
    valid_cats = [c for c in categories if c["kind"] == edit_kind]
    cat_name_to_id = {c["name"]: c["id"] for c in valid_cats}
    cat_names = list(cat_name_to_id.keys())
    default_cat_idx = (
        cat_names.index(selected_tx["category_name"])
        if selected_tx["category_name"] in cat_names
        else 0
    )
    default_pm_idx = (
        payment_methods.index(selected_tx["payment_method"])
        if selected_tx["payment_method"] in payment_methods
        else 0
    )

    with st.form(f"edit_tx_{selected_tx['id']}"):
        c1, c2 = st.columns(2)
        with c1:
            new_title = st.text_input("Title", value=selected_tx["title"])
            new_amount = st.number_input(
                f"Amount ({CURRENCY})",
                min_value=0.01,
                value=float(selected_tx["amount"]),
                step=1.00,
                format="%.2f",
            )
            new_cat_name = st.selectbox("Category", cat_names, index=default_cat_idx)
        with c2:
            new_date = st.date_input(
                "Date",
                value=date.fromisoformat(selected_tx["transaction_date"]),
            )
            new_pm = st.selectbox("Payment Method", payment_methods, index=default_pm_idx)
            new_notes = st.text_area("Notes", value=selected_tx["notes"] or "")

        btn_save, btn_delete = st.columns(2)
        save_clicked = btn_save.form_submit_button("Update Transaction", type="primary", width="stretch")
        delete_clicked = btn_delete.form_submit_button("Delete Transaction", width="stretch")

        if save_clicked:
            try:
                client.update_transaction(
                    selected_tx["id"],
                    {
                        "title": new_title.strip(),
                        "amount": float(new_amount),
                        "category_id": cat_name_to_id[new_cat_name],
                        "payment_method": new_pm,
                        "transaction_date": new_date.isoformat(),
                        "notes": new_notes.strip() or None,
                    },
                )
                st.success("Transaction updated.")
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))

        if delete_clicked:
            try:
                client.delete_transaction(selected_tx["id"])
                st.success("Transaction deleted.")
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))


def render_budgets(categories: list[dict[str, Any]]) -> None:
    st.title("Monthly Budgets")

    today = date.today()
    month_col1, month_col2 = st.columns(2)
    with month_col1:
        year = st.number_input("Year", min_value=2000, max_value=2100, value=today.year, step=1)
    with month_col2:
        month_num = st.selectbox(
            "Month",
            options=list(range(1, 13)),
            index=today.month - 1,
            format_func=lambda m: date(2000, m, 1).strftime("%B"),
        )
    selected_month = f"{int(year):04d}-{int(month_num):02d}"

    expense_categories = [c for c in categories if c["kind"] == "expense"]
    if not expense_categories:
        st.warning("Create an expense category first.")
        return

    with st.form("upsert_budget_form"):
        st.subheader(f"Set or Update Budget for {selected_month}")
        c1, c2 = st.columns(2)
        cat_map = {c["name"]: c["id"] for c in expense_categories}
        with c1:
            cat_name = st.selectbox("Expense Category", list(cat_map.keys()))
        with c2:
            limit_amount = st.number_input(
                f"Monthly Limit ({CURRENCY})",
                min_value=1.00,
                value=500.00,
                step=25.00,
                format="%.2f",
            )
        if st.form_submit_button("Save Budget", type="primary"):
            try:
                client.upsert_budget(cat_map[cat_name], selected_month, float(limit_amount))
                st.success(f"Saved budget for **{cat_name}** ({selected_month}).")
                st.rerun()
            except ApiError as exc:
                st.error(str(exc))

    budgets = client.list_budgets(selected_month)
    st.subheader(f"Budget Tracking ({selected_month})")
    if not budgets:
        st.info("No budgets configured for this month yet.")
        return

    for item in budgets:
        ratio = min(item["percent_used"] / 100.0, 1.0)
        status_text = (
            f"Over budget by {fmt_money(abs(item['remaining']))}"
            if item["is_over_budget"]
            else f"{fmt_money(item['remaining'])} remaining"
        )
        header_col, del_col = st.columns([5, 1.3], vertical_alignment="center")
        with header_col:
            st.markdown(
                f"**{item['category_name']}** — "
                f"{fmt_money(item['spent'])} / {fmt_money(item['monthly_limit'])} "
                f"({item['percent_used']}%) · {status_text}"
            )
            st.progress(ratio)
        with del_col:
            if st.button("Delete", key=f"del_budget_{item['id']}", width="stretch"):
                try:
                    client.delete_budget(item["id"])
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))


def render_categories(categories: list[dict[str, Any]]) -> None:
    st.title("Categories")

    with st.form("add_category_form", clear_on_submit=True):
        st.subheader("Create Category")
        c1, c2, c3 = st.columns([2, 1, 1])
        with c1:
            name = st.text_input("Category Name", placeholder="e.g., Subscriptions")
        with c2:
            kind = st.selectbox("Type", ["expense", "income"])
        with c3:
            color = st.color_picker("Color", value="#6366F1")
        if st.form_submit_button("Add Category", type="primary"):
            if not name.strip():
                st.error("Category name is required.")
            else:
                try:
                    client.create_category(name.strip(), kind, color)
                    st.success(f"Created category **{name.strip()}**.")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))

    exp_col, inc_col = st.columns(2)
    for col, group_kind, heading in (
        (exp_col, "expense", "Expense Categories"),
        (inc_col, "income", "Income Categories"),
    ):
        with col:
            st.subheader(heading)
            group = [c for c in categories if c["kind"] == group_kind]
            for cat in group:
                row_l, row_r = st.columns([3.5, 1.5], vertical_alignment="center")
                with row_l:
                    st.markdown(
                        f"<span style='display:inline-block;width:12px;height:12px;"
                        f"border-radius:3px;background:{cat['color']};margin-right:8px;'></span>"
                        f"{cat['name']}",
                        unsafe_allow_html=True,
                    )
                with row_r:
                    if st.button("Delete", key=f"del_cat_{cat['id']}", width="stretch"):
                        try:
                            client.delete_category(cat["id"])
                            st.rerun()
                        except ApiError as exc:
                            st.error(str(exc))


def main() -> None:
    st.sidebar.title("💳 Expense Tracker")
    page = st.sidebar.radio(
        "Navigate",
        ["Dashboard", "Add Transaction", "Transactions", "Budgets", "Categories"],
    )
    st.sidebar.divider()
    st.sidebar.caption(f"API: `{API_BASE_URL}`")

    try:
        client.health()
        categories = client.list_categories()
        meta = client.get_metadata()
        payment_methods = meta.get("payment_methods", ["Card", "Cash", "Other"])
    except ApiError as exc:
        st.error(str(exc))
        st.info(
            "Make sure the FastAPI server is running in another terminal:\n\n"
            "```bash\nuvicorn backend.main:app --reload --port 8000\n```"
        )
        return

    if page == "Dashboard":
        render_dashboard(categories)
    elif page == "Add Transaction":
        render_add_transaction(categories, payment_methods)
    elif page == "Transactions":
        render_transactions(categories, payment_methods)
    elif page == "Budgets":
        render_budgets(categories)
    elif page == "Categories":
        render_categories(categories)


if __name__ == "__main__":
    main()

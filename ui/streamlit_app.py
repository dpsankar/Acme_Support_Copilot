"""Acme Support Desk Streamlit application."""

import os
from collections.abc import Callable
from typing import Any

import httpx
import streamlit as st

from ui.api_client import (
    NEXT_ORDER_STATUS,
    AcmeClient,
    ApiError,
)


def call_api(operation: Callable[[AcmeClient], Any]) -> Any:
    """Run an API operation with user-facing error handling."""
    try:
        return operation(AcmeClient())
    except ApiError as exc:
        st.error(f"{exc.status_code} — {exc.detail}")
        return None
    except httpx.RequestError:
        api_url = os.getenv("ACME_API_URL", "http://127.0.0.1:8000")
        st.error(
            f"Cannot reach the API at {api_url}. "
            "Start it with uvicorn app.main:app --reload"
        )
        st.stop()


def show_success() -> None:
    message = st.session_state.pop("ui_success", None)
    if message:
        st.success(message)


def optional_customer_id(value: str) -> int | None:
    if not value.strip():
        return None
    try:
        return int(value)
    except ValueError:
        st.error("Customer ID must be an integer")
        st.stop()


def dashboard_page() -> None:
    st.header("Dashboard")
    show_success()

    counts = call_api(lambda acme: acme.ticket_counts())
    if counts is not None:
        columns = st.columns(4)
        for column, status in zip(
            columns, ("open", "in_progress", "resolved", "closed"), strict=True
        ):
            column.metric(status.replace("_", " ").title(), counts[status])

    tickets = call_api(
        lambda acme: acme.list_tickets(
            status="open",
            priority="high",
            page=1,
            page_size=10,
        )
    )
    if tickets is not None:
        st.subheader("Newest open high-priority tickets")
        st.dataframe(tickets["items"], hide_index=True)


def customers_page() -> None:
    st.header("Customers")
    show_success()

    city = st.text_input("City", value="")
    page = st.number_input("Page", min_value=1, value=1, step=1)

    customers = call_api(
        lambda acme: acme.list_customers(
            city=city or None,
            page=int(page),
            page_size=20,
        )
    )
    if customers is not None:
        st.caption(f"{customers['total']} result(s)")
        st.dataframe(customers["items"], hide_index=True)

    st.subheader("Customer details")
    customer_id = st.number_input(
        "Customer ID",
        min_value=1,
        value=1,
        step=1,
    )
    if st.button("Look up customer"):
        customer = call_api(lambda acme: acme.get_customer(int(customer_id)))
        if customer is not None:
            st.json(customer)
            orders = call_api(lambda acme: acme.customer_orders(int(customer_id)))
            if orders is not None:
                st.dataframe(orders, hide_index=True)


def orders_page() -> None:
    st.header("Orders")
    show_success()

    status = st.selectbox(
        "Status",
        ["All", "placed", "shipped", "delivered", "returned", "refunded"],
    )
    customer_id = st.text_input("Customer ID", value="")
    date_from = st.date_input("Date from", value=None)
    date_to = st.date_input("Date to", value=None)
    page = st.number_input("Page", min_value=1, value=1, step=1)

    customer_filter = optional_customer_id(customer_id)
    orders = call_api(
        lambda acme: acme.search_orders(
            status=None if status == "All" else status,
            customer_id=customer_filter,
            date_from=date_from.isoformat() if date_from else None,
            date_to=date_to.isoformat() if date_to else None,
            page=int(page),
            page_size=20,
        )
    )
    if orders is not None:
        st.caption(f"{orders['total']} result(s)")
        st.dataframe(orders["items"], hide_index=True)

    st.subheader("Order details")
    order_id = st.text_input("Order ID", value="")
    if st.button("Look up order") and order_id:
        order = call_api(lambda acme: acme.get_order(order_id))
        if order is not None:
            st.json(order)
            next_status = NEXT_ORDER_STATUS.get(order["status"])
            if next_status and st.button(f"Move to {next_status}"):
                updated = call_api(
                    lambda acme: acme.update_order_status(
                        order_id,
                        next_status,
                    )
                )
                if updated is not None:
                    st.session_state["ui_success"] = f"Order moved to {next_status}"
                    st.rerun()


def tickets_page() -> None:
    st.header("Tickets")
    show_success()

    queue_tab, details_tab, raise_tab = st.tabs(
        ["Queue", "Ticket details", "Raise a ticket"]
    )

    with queue_tab:
        status = st.selectbox(
            "Status",
            ["All", "open", "in_progress", "resolved", "closed"],
        )
        priority = st.selectbox(
            "Priority",
            ["All", "low", "medium", "high"],
        )
        customer_id = st.text_input(
            "Customer ID", value="", key="ticket_queue_customer"
        )
        page = st.number_input(
            "Page",
            min_value=1,
            value=1,
            step=1,
            key="ticket_queue_page",
        )

        customer_filter = optional_customer_id(customer_id)
        tickets = call_api(
            lambda acme: acme.list_tickets(
                status=None if status == "All" else status,
                priority=None if priority == "All" else priority,
                customer_id=customer_filter,
                page=int(page),
                page_size=20,
            )
        )
        if tickets is not None:
            st.caption(f"{tickets['total']} result(s)")
            st.dataframe(tickets["items"], hide_index=True)

    with details_tab:
        ticket_id = st.number_input(
            "Ticket ID",
            min_value=1,
            value=1,
            step=1,
        )
        if st.button("Look up ticket"):
            ticket = call_api(lambda acme: acme.get_ticket(int(ticket_id)))
            if ticket is not None:
                st.json(ticket)
                if ticket["status"] != "closed":
                    new_status = st.selectbox(
                        "New status",
                        ["open", "in_progress", "resolved", "closed"],
                        key=f"ticket_status_{ticket_id}",
                    )
                    if st.button("Change status"):
                        updated = call_api(
                            lambda acme: acme.update_ticket_status(
                                int(ticket_id),
                                new_status,
                            )
                        )
                        if updated is not None:
                            st.session_state["ui_success"] = (
                                f"Ticket moved to {new_status}"
                            )
                            st.rerun()

    with raise_tab:
        with st.form("raise_ticket"):
            customer_id = st.number_input(
                "Customer ID",
                min_value=1,
                value=1,
                step=1,
            )
            order_id = st.text_input("Order ID (optional)", value="")
            subject = st.text_input("Subject")
            message = st.text_area("Message")
            channel = st.selectbox(
                "Channel",
                ["email", "chat", "whatsapp", "phone"],
            )
            priority = st.selectbox(
                "Priority",
                ["low", "medium", "high"],
                index=1,
            )
            submitted = st.form_submit_button("Raise ticket")

        if submitted:
            created = call_api(
                lambda acme: acme.create_ticket(
                    customer_id=int(customer_id),
                    subject=subject,
                    message=message,
                    order_id=order_id.strip() or None,
                    channel=channel,
                    priority=priority,
                )
            )
            if created is not None:
                st.session_state["ui_success"] = f"Ticket #{created['id']} raised"
                st.rerun()


st.set_page_config(page_title="Acme Support Desk", layout="wide")
st.sidebar.title("Acme Support Desk")
page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "Customers", "Orders", "Tickets"],
)

if page == "Dashboard":
    dashboard_page()
elif page == "Customers":
    customers_page()
elif page == "Orders":
    orders_page()
else:
    tickets_page()

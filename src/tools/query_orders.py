"""Tool 1: query_orders — retrieve filtered order records."""

from src.db import execute_query, execute_scalar
from src.schemas.models import (
    QueryOrdersInput,
    QueryOrdersOutput,
    OrderRecord,
)


def run(input: QueryOrdersInput) -> QueryOrdersOutput:
    """Query orders with optional filters."""
    conditions = []
    params: list = []
    query_applied: dict = {}

    if input.start_date:
        conditions.append("o.order_date >= ?")
        params.append(input.start_date)
        query_applied["start_date"] = input.start_date

    if input.end_date:
        conditions.append("o.order_date <= ?")
        params.append(input.end_date)
        query_applied["end_date"] = input.end_date

    if input.segment:
        conditions.append("c.segment = ?")
        params.append(input.segment)
        query_applied["segment"] = input.segment

    if input.status:
        conditions.append("o.status = ?")
        params.append(input.status)
        query_applied["status"] = input.status

    if input.payment_method:
        conditions.append("o.payment_method = ?")
        params.append(input.payment_method)
        query_applied["payment_method"] = input.payment_method

    if input.city:
        conditions.append("o.city = ?")
        params.append(input.city)
        query_applied["city"] = input.city

    if input.category:
        query_applied["category"] = input.category

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    base_join = (
        "FROM orders o "
        "JOIN customers c ON c.customer_id = o.customer_id"
    )

    if input.category:
        base_join += (
            " JOIN order_items oi ON oi.order_id = o.order_id"
            " JOIN products p ON p.product_id = oi.product_id"
        )
        where_clause = (where_clause + " AND p.category = ?") if where_clause != "1=1" else "p.category = ?"
        params_for_cat = list(params) + [input.category]
    else:
        params_for_cat = list(params)

    count_query = f"SELECT COUNT(DISTINCT o.order_id) {base_join} WHERE {where_clause}"
    total_count = execute_scalar(count_query, tuple(params_for_cat))

    select_query = (
        f"SELECT DISTINCT o.order_id, o.customer_id, o.order_date, o.total_amount, "
        f"o.discount_amount, o.status, o.payment_method, o.city, c.segment "
        f"{base_join} WHERE {where_clause} "
        f"ORDER BY o.total_amount DESC LIMIT ?"
    )
    rows = execute_query(select_query, tuple(params_for_cat + [input.limit]))

    records = [OrderRecord(**row) for row in rows]

    warning = None
    if total_count > input.limit:
        warning = f"Showing {input.limit} of {total_count} matching orders (ordered by amount descending)."

    return QueryOrdersOutput(
        records=records,
        total_count=total_count,
        query_applied=query_applied,
        warning=warning,
    )

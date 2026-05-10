"""Tool 1: query_transactions — retrieve filtered transaction records."""

from src.db import execute_query, execute_scalar
from src.schemas.models import (
    QueryTransactionsInput,
    QueryTransactionsOutput,
    TransactionRecord,
)


def run(input: QueryTransactionsInput) -> QueryTransactionsOutput:
    """Query transactions with optional filters."""
    conditions = []
    params: list = []
    query_applied: dict = {}

    if input.start_date:
        conditions.append("txn_date >= ?")
        params.append(input.start_date)
        query_applied["start_date"] = input.start_date

    if input.end_date:
        conditions.append("txn_date <= ?")
        params.append(input.end_date)
        query_applied["end_date"] = input.end_date

    if input.segment:
        conditions.append("segment = ?")
        params.append(input.segment)
        query_applied["segment"] = input.segment

    if input.category:
        conditions.append("category = ?")
        params.append(input.category)
        query_applied["category"] = input.category

    if input.merchant:
        conditions.append("merchant LIKE ?")
        params.append(f"%{input.merchant}%")
        query_applied["merchant"] = input.merchant

    if input.status:
        conditions.append("status = ?")
        params.append(input.status)
        query_applied["status"] = input.status

    where_clause = " AND ".join(conditions) if conditions else "1=1"

    # Get total count
    count_query = f"SELECT COUNT(*) FROM transactions WHERE {where_clause}"
    total_count = execute_scalar(count_query, tuple(params))

    # Get records with limit
    select_query = (
        f"SELECT id, user_id, txn_date, amount, category, merchant, "
        f"status, reward_earned, segment "
        f"FROM transactions WHERE {where_clause} "
        f"ORDER BY amount DESC LIMIT ?"
    )
    rows = execute_query(select_query, tuple(params + [input.limit]))

    records = [TransactionRecord(**row) for row in rows]

    warning = None
    if total_count > input.limit:
        warning = f"Showing {input.limit} of {total_count} matching records (ordered by amount descending)."

    return QueryTransactionsOutput(
        records=records,
        total_count=total_count,
        query_applied=query_applied,
        warning=warning,
    )

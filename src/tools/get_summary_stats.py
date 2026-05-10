"""Tool 2: get_summary_stats — compute aggregate metrics over a dataset slice."""

from src.db import execute_query
from src.schemas.models import (
    GetSummaryStatsInput,
    GetSummaryStatsOutput,
    SummaryStatRow,
)


def _build_where(input: GetSummaryStatsInput) -> tuple[str, list]:
    conditions = []
    params: list = []
    if input.start_date:
        conditions.append("o.order_date >= ?")
        params.append(input.start_date)
    if input.end_date:
        conditions.append("o.order_date <= ?")
        params.append(input.end_date)
    if input.segment:
        conditions.append("c.segment = ?")
        params.append(input.segment)
    where = " AND ".join(conditions) if conditions else "1=1"
    return where, params


def _period_label(input: GetSummaryStatsInput) -> str:
    parts = []
    if input.start_date:
        parts.append(f"from {input.start_date}")
    if input.end_date:
        parts.append(f"to {input.end_date}")
    if input.segment:
        parts.append(f"segment={input.segment}")
    return " ".join(parts) if parts else "all time"


METRIC_QUERIES = {}


def _register(name):
    def decorator(fn):
        METRIC_QUERIES[name] = fn
        return fn
    return decorator


@_register("total_revenue")
def _total_revenue(input, where, params, group_col):
    sql = (
        f"SELECT {group_col} AS group_label, "
        f"ROUND(SUM(o.total_amount), 2) AS metric_value, "
        f"COUNT(*) AS sample_size "
        f"FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        f"WHERE o.status != 'Cancelled' AND {where} "
        f"GROUP BY {group_col} ORDER BY metric_value DESC"
    )
    return sql, params


@_register("avg_order_value")
def _avg_order_value(input, where, params, group_col):
    sql = (
        f"SELECT {group_col} AS group_label, "
        f"ROUND(AVG(o.total_amount), 2) AS metric_value, "
        f"COUNT(*) AS sample_size "
        f"FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        f"WHERE o.status != 'Cancelled' AND {where} "
        f"GROUP BY {group_col} ORDER BY metric_value DESC"
    )
    return sql, params


@_register("order_count")
def _order_count(input, where, params, group_col):
    sql = (
        f"SELECT {group_col} AS group_label, "
        f"COUNT(*) AS metric_value, "
        f"COUNT(*) AS sample_size "
        f"FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        f"WHERE {where} "
        f"GROUP BY {group_col} ORDER BY metric_value DESC"
    )
    return sql, params


@_register("return_rate")
def _return_rate(input, where, params, group_col):
    sql = (
        f"SELECT {group_col} AS group_label, "
        f"ROUND(100.0 * SUM(CASE WHEN o.status = 'Returned' THEN 1 ELSE 0 END) "
        f"/ MAX(COUNT(*), 1), 2) AS metric_value, "
        f"COUNT(*) AS sample_size "
        f"FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        f"WHERE {where} "
        f"GROUP BY {group_col} ORDER BY metric_value DESC"
    )
    return sql, params


@_register("cancellation_rate")
def _cancellation_rate(input, where, params, group_col):
    sql = (
        f"SELECT {group_col} AS group_label, "
        f"ROUND(100.0 * SUM(CASE WHEN o.status = 'Cancelled' THEN 1 ELSE 0 END) "
        f"/ MAX(COUNT(*), 1), 2) AS metric_value, "
        f"COUNT(*) AS sample_size "
        f"FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        f"WHERE {where} "
        f"GROUP BY {group_col} ORDER BY metric_value DESC"
    )
    return sql, params


@_register("avg_discount")
def _avg_discount(input, where, params, group_col):
    sql = (
        f"SELECT {group_col} AS group_label, "
        f"ROUND(AVG(o.discount_amount), 2) AS metric_value, "
        f"COUNT(*) AS sample_size "
        f"FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
        f"WHERE {where} "
        f"GROUP BY {group_col} ORDER BY metric_value DESC"
    )
    return sql, params


def run(input: GetSummaryStatsInput) -> GetSummaryStatsOutput:
    where, params = _build_where(input)

    group_map = {
        "segment": "c.segment",
        "category": "p.category",
        "order_month": "o.order_month",
        "city": "o.city",
        "payment_method": "o.payment_method",
    }
    group_col = group_map.get(input.group_by, "'all'")

    needs_product_join = input.group_by == "category"

    metric_fn = METRIC_QUERIES.get(input.metric)
    if metric_fn is None:
        raise ValueError(f"Unknown metric: {input.metric}")

    sql, query_params = metric_fn(input, where, list(params), group_col)

    if needs_product_join and "JOIN order_items" not in sql:
        sql = sql.replace(
            "FROM orders o JOIN customers c ON c.customer_id = o.customer_id",
            "FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
            "JOIN order_items oi ON oi.order_id = o.order_id "
            "JOIN products p ON p.product_id = oi.product_id",
        )

    rows = execute_query(sql, tuple(query_params))

    stat_rows = [
        SummaryStatRow(
            group_label=str(r["group_label"]),
            metric_value=float(r["metric_value"]),
            sample_size=int(r["sample_size"]),
        )
        for r in rows
    ]

    overall = sum(r.metric_value for r in stat_rows) / max(len(stat_rows), 1) if stat_rows else 0.0
    if input.metric in ("total_revenue", "order_count"):
        overall = sum(r.metric_value for r in stat_rows)

    return GetSummaryStatsOutput(
        metric=input.metric,
        rows=stat_rows,
        overall_value=round(overall, 2),
        period=_period_label(input),
        note=None,
    )

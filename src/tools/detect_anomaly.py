"""Tool 4: detect_anomaly — flag statistical outliers using Z-scores."""

import math
from src.db import execute_query
from src.schemas.models import (
    DetectAnomalyInput,
    DetectAnomalyOutput,
    AnomalyRecord,
)


def _build_metric_query(metric: str, group_by: str) -> str:
    group_map = {
        "order_month": "o.order_month",
        "segment": "c.segment",
        "city": "o.city",
        "category": "p.category",
    }
    group_col = group_map.get(group_by)
    if group_col is None:
        raise ValueError(f"Unknown group_by: {group_by}. Valid: order_month, segment, city, category")

    needs_product_join = group_by == "category"
    base_join = "FROM orders o JOIN customers c ON c.customer_id = o.customer_id"
    if needs_product_join:
        base_join += (
            " JOIN order_items oi ON oi.order_id = o.order_id"
            " JOIN products p ON p.product_id = oi.product_id"
        )

    metric_expr_map = {
        "daily_revenue": "ROUND(SUM(o.total_amount), 2)",
        "order_count": "COUNT(DISTINCT o.order_id)",
        "return_rate": "ROUND(100.0 * SUM(CASE WHEN o.status = 'Returned' THEN 1 ELSE 0 END) / MAX(COUNT(*), 1), 2)",
    }
    metric_expr = metric_expr_map.get(metric)
    if metric_expr is None:
        raise ValueError(f"Unknown metric: {metric}. Valid: daily_revenue, order_count, return_rate")

    sql = (
        f"SELECT {group_col} AS group_label, "
        f"{metric_expr} AS metric_value "
        f"{base_join} "
        f"WHERE o.status != 'Cancelled' "
        f"GROUP BY {group_col} "
        f"ORDER BY group_label"
    )
    return sql


def run(input: DetectAnomalyInput) -> DetectAnomalyOutput:
    sql = _build_metric_query(input.metric, input.group_by)
    rows = execute_query(sql)

    values = [float(r["metric_value"]) for r in rows]
    labels = [str(r["group_label"]) for r in rows]

    if len(values) < 3:
        return DetectAnomalyOutput(
            metric=input.metric,
            anomalies=[],
            baseline_mean=sum(values) / max(len(values), 1),
            baseline_std=0.0,
            method="z_score",
        )

    mean = sum(values) / len(values)
    variance = sum((v - mean) ** 2 for v in values) / len(values)
    std = math.sqrt(variance)

    anomalies = []
    if std > 0:
        for label, value in zip(labels, values):
            z = (value - mean) / std
            if abs(z) >= input.threshold_z:
                anomalies.append(
                    AnomalyRecord(
                        group_label=label,
                        metric_value=value,
                        z_score=round(z, 2),
                        direction="HIGH" if z > 0 else "LOW",
                    )
                )

    return DetectAnomalyOutput(
        metric=input.metric,
        anomalies=anomalies,
        baseline_mean=round(mean, 2),
        baseline_std=round(std, 2),
        method="z_score",
    )

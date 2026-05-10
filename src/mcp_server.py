"""
MCP Server for DataMCP.
Registers all 4 tools with the MCP SDK and routes incoming calls.
Invalid inputs return ToolErrorResponse rather than raising exceptions.
"""

import sys
import os
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from mcp.server.fastmcp import FastMCP
    _mcp_available = True
except ImportError:
    _mcp_available = False

from src.schemas.models import (
    QueryOrdersInput,
    QueryOrdersOutput,
    GetSummaryStatsInput,
    GetSummaryStatsOutput,
    LookupSchemaInput,
    LookupSchemaOutput,
    DetectAnomalyInput,
    DetectAnomalyOutput,
    ToolErrorResponse,
)
from src.tools import query_orders, get_summary_stats, lookup_schema, detect_anomaly

if _mcp_available:
    mcp_server = FastMCP(
        name="DataMCP",
        instructions=(
            "DataMCP is an ecommerce analytics assistant. Use the available tools to "
            "answer questions about orders, customers, products, revenue, and return rates. "
            "Choose the most specific tool for each question."
        ),
    )


def _tool_decorator(fn):
    """Apply @_tool_decorator only when MCP is available."""
    if _mcp_available:
        return mcp_server.tool()(fn)
    return fn


def _error_response(tool_name: str, error_code: str, message: str) -> dict:
    return ToolErrorResponse(
        tool_name=tool_name,
        error_code=error_code,
        user_message=message,
    ).model_dump()


@_tool_decorator
def query_orders_tool(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    segment: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    payment_method: Optional[str] = None,
    city: Optional[str] = None,
    limit: int = 20,
) -> dict:
    """Retrieve filtered order records. Use when the user asks about specific
    orders — by date range, customer segment, product category, order status,
    payment method, or city. Returns individual order records ordered by amount."""
    try:
        input_model = QueryOrdersInput(
            start_date=start_date,
            end_date=end_date,
            segment=segment,
            category=category,
            status=status,
            payment_method=payment_method,
            city=city,
            limit=limit,
        )
        result = query_orders.run(input_model)
        return result.model_dump()
    except Exception as e:
        return _error_response("query_orders", "INVALID_ARGUMENT", str(e))


@_tool_decorator
def get_summary_stats_tool(
    metric: str,
    group_by: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    segment: Optional[str] = None,
) -> dict:
    """Compute aggregate metrics over a dataset slice. Use when the user asks about
    totals, averages, counts, or rates — e.g. 'What is total revenue?',
    'What is the average order value by city?', 'What is the return rate by segment?'.

    Available metrics: total_revenue, avg_order_value, order_count,
    return_rate, cancellation_rate, avg_discount.

    Available group_by: segment, category, order_month, city, payment_method."""
    try:
        input_model = GetSummaryStatsInput(
            metric=metric,
            group_by=group_by,
            start_date=start_date,
            end_date=end_date,
            segment=segment,
        )
        result = get_summary_stats.run(input_model)
        return result.model_dump()
    except Exception as e:
        return _error_response("get_summary_stats", "INVALID_ARGUMENT", str(e))


@_tool_decorator
def lookup_schema_tool(
    table_name: str,
) -> dict:
    """Return the schema of a database table with column names, types, and sample values.
    Use when the user asks about table structure, available fields, or column values.

    Available tables: customers, products, orders, order_items."""
    try:
        input_model = LookupSchemaInput(table_name=table_name)
        result = lookup_schema.run(input_model)
        return result.model_dump()
    except Exception as e:
        return _error_response("lookup_schema", "INVALID_ARGUMENT", str(e))


@_tool_decorator
def detect_anomaly_tool(
    metric: str,
    group_by: str,
    threshold_z: float = 2.0,
) -> dict:
    """Flag statistical outliers in a metric using Z-scores.
    Use when the user asks about unusual patterns, abnormal values, or anomalies.

    Available metrics: daily_revenue, order_count, return_rate.
    Available group_by: order_month, segment, city, category."""
    try:
        input_model = DetectAnomalyInput(
            metric=metric,
            group_by=group_by,
            threshold_z=threshold_z,
        )
        result = detect_anomaly.run(input_model)
        return result.model_dump()
    except Exception as e:
        return _error_response("detect_anomaly", "INVALID_ARGUMENT", str(e))


# ─── Direct call interface (for orchestrator, bypasses MCP transport) ─────────

TOOL_REGISTRY = {
    "query_orders": {
        "handler": query_orders.run,
        "input_model": QueryOrdersInput,
        "description": "Retrieve filtered order records.",
    },
    "get_summary_stats": {
        "handler": get_summary_stats.run,
        "input_model": GetSummaryStatsInput,
        "description": "Compute aggregate metrics over a dataset slice.",
    },
    "lookup_schema": {
        "handler": lookup_schema.run,
        "input_model": LookupSchemaInput,
        "description": "Return table schema with column info and sample values.",
    },
    "detect_anomaly": {
        "handler": detect_anomaly.run,
        "input_model": DetectAnomalyInput,
        "description": "Flag statistical outliers using Z-scores.",
    },
}


def call_tool(tool_name: str, arguments: dict) -> dict:
    """Call a tool by name with arguments dict. Returns result or ToolErrorResponse."""
    entry = TOOL_REGISTRY.get(tool_name)
    if entry is None:
        return _error_response(tool_name, "INVALID_ARGUMENT", f"Unknown tool: {tool_name}")

    try:
        input_model = entry["input_model"](**arguments)
        result = entry["handler"](input_model)
        return result.model_dump()
    except Exception as e:
        return _error_response(tool_name, "QUERY_FAILED", str(e))


def get_tool_descriptions() -> list[dict]:
    """Return tool descriptions for the orchestrator's system prompt."""
    descriptions = []
    for name, entry in TOOL_REGISTRY.items():
        schema = entry["input_model"].model_json_schema()
        descriptions.append({
            "name": name,
            "description": entry["description"],
            "input_schema": schema,
        })
    return descriptions


if __name__ == "__main__":
    if _mcp_available:
        mcp_server.run()
    else:
        print("MCP not available (requires Python 3.10+). Run via Streamlit instead.")

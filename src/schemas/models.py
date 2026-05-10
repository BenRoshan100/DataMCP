"""All Pydantic v2 input/output schemas for DataMCP tools and failure modes."""

from typing import List, Optional
from pydantic import BaseModel, Field


# ─── Tool 1: query_orders ─────────────────────────────────────────────────────

class QueryOrdersInput(BaseModel):
    start_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    end_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    segment: Optional[str] = Field(None, description="Premium | Regular | New | Churned")
    category: Optional[str] = Field(None, description="Electronics | Clothing | Home & Kitchen | Books | Sports | Beauty | Toys")
    status: Optional[str] = Field(None, description="Delivered | Shipped | Processing | Cancelled | Returned")
    payment_method: Optional[str] = Field(None, description="Credit Card | Debit Card | UPI | Net Banking | COD | Wallet")
    city: Optional[str] = None
    limit: int = Field(20, ge=1, le=100)


class OrderRecord(BaseModel):
    order_id: str
    customer_id: str
    order_date: str
    total_amount: float
    discount_amount: float
    status: str
    payment_method: str
    city: str
    segment: str


class QueryOrdersOutput(BaseModel):
    records: List[OrderRecord]
    total_count: int
    query_applied: dict
    warning: Optional[str] = None


# ─── Tool 2: get_summary_stats ────────────────────────────────────────────────

class GetSummaryStatsInput(BaseModel):
    metric: str = Field(
        ...,
        description=(
            "total_revenue | avg_order_value | order_count | "
            "return_rate | cancellation_rate | avg_discount"
        ),
    )
    group_by: Optional[str] = Field(None, description="segment | category | order_month | city | payment_method")
    start_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    end_date: Optional[str] = Field(None, description="YYYY-MM-DD")
    segment: Optional[str] = None


class SummaryStatRow(BaseModel):
    group_label: str
    metric_value: float
    sample_size: int


class GetSummaryStatsOutput(BaseModel):
    metric: str
    rows: List[SummaryStatRow]
    overall_value: float
    period: str
    note: Optional[str] = None


# ─── Tool 3: lookup_schema ────────────────────────────────────────────────────

class LookupSchemaInput(BaseModel):
    table_name: str = Field(..., description="customers | products | orders | order_items")


class ColumnInfo(BaseModel):
    name: str
    type: str
    sample_values: List[str]


class LookupSchemaOutput(BaseModel):
    table_name: str
    columns: List[ColumnInfo]
    row_count: int


# ─── Tool 4: detect_anomaly ───────────────────────────────────────────────────

class DetectAnomalyInput(BaseModel):
    metric: str = Field(..., description="daily_revenue | order_count | return_rate")
    group_by: str = Field(..., description="order_month | segment | city | category")
    threshold_z: float = Field(2.0, description="Z-score threshold for anomaly detection")


class AnomalyRecord(BaseModel):
    group_label: str
    metric_value: float
    z_score: float
    direction: str  # HIGH | LOW


class DetectAnomalyOutput(BaseModel):
    metric: str
    anomalies: List[AnomalyRecord]
    baseline_mean: float
    baseline_std: float
    method: str = "z_score"


# ─── Failure Mode Schemas ─────────────────────────────────────────────────────

class AmbiguousQueryResponse(BaseModel):
    type: str = "clarification_needed"
    message: str
    suggestions: List[str]


class EmptyResultResponse(BaseModel):
    type: str = "empty_result"
    query_applied: dict
    message: str
    suggestion: str


class ToolErrorResponse(BaseModel):
    type: str = "tool_error"
    tool_name: str
    error_code: str  # QUERY_FAILED | INVALID_ARGUMENT | TIMEOUT
    user_message: str
    logged: bool = True

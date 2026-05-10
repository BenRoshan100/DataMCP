"""Tool 3: lookup_schema — return table schema with sample values."""

from src.db import get_table_info, get_sample_values, execute_scalar
from src.schemas.models import (
    LookupSchemaInput,
    LookupSchemaOutput,
    ColumnInfo,
)

VALID_TABLES = {"customers", "products", "orders", "order_items"}

TYPE_MAP = {
    "TEXT": "TEXT",
    "REAL": "REAL",
    "INTEGER": "INTEGER",
    "DATE": "DATE",
}


def run(input: LookupSchemaInput) -> LookupSchemaOutput:
    table = input.table_name.strip().lower()
    if table not in VALID_TABLES:
        raise ValueError(
            f"Unknown table '{input.table_name}'. Valid tables: {', '.join(sorted(VALID_TABLES))}"
        )

    pragma_rows = get_table_info(table)
    row_count = execute_scalar(f"SELECT COUNT(*) FROM [{table}]")

    columns = []
    for col in pragma_rows:
        col_type = col.get("type", "TEXT")
        readable_type = TYPE_MAP.get(col_type.upper(), col_type)
        samples = get_sample_values(table, col["name"], limit=3)
        columns.append(
            ColumnInfo(
                name=col["name"],
                type=readable_type,
                sample_values=samples,
            )
        )

    return LookupSchemaOutput(
        table_name=table,
        columns=columns,
        row_count=row_count,
    )

"""20 benchmark queries with ground truth tool routing."""

ROUTING_GROUND_TRUTH = [
    {
        "id": 1,
        "query": "What was total revenue last month?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 2,
        "query": "How many orders were placed in Q1 2026?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 3,
        "query": "What is the average order value by customer segment?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 4,
        "query": "Show me orders above $500 in January 2026",
        "expected_tool": "query_orders",
    },
    {
        "id": 5,
        "query": "List all cancelled orders from Premium customers",
        "expected_tool": "query_orders",
    },
    {
        "id": 6,
        "query": "What is the return rate by product category?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 7,
        "query": "Show me Electronics orders from Mumbai",
        "expected_tool": "query_orders",
    },
    {
        "id": 8,
        "query": "What columns does the orders table have?",
        "expected_tool": "lookup_schema",
    },
    {
        "id": 9,
        "query": "What fields are available in the order_items table?",
        "expected_tool": "lookup_schema",
    },
    {
        "id": 10,
        "query": "What are the possible values for the segment column in customers?",
        "expected_tool": "lookup_schema",
    },
    {
        "id": 11,
        "query": "Were there any unusual months in total revenue?",
        "expected_tool": "detect_anomaly",
    },
    {
        "id": 12,
        "query": "Any cities with abnormally high order counts?",
        "expected_tool": "detect_anomaly",
    },
    {
        "id": 13,
        "query": "Are there segments with anomalously high return rates?",
        "expected_tool": "detect_anomaly",
    },
    {
        "id": 14,
        "query": "How did monthly revenue change over time?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 15,
        "query": "What is the cancellation rate by payment method?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 16,
        "query": "Show the top 10 highest value orders overall",
        "expected_tool": "query_orders",
    },
    {
        "id": 17,
        "query": "What is the average discount given to Churned customers?",
        "expected_tool": "get_summary_stats",
    },
    {
        "id": 18,
        "query": "List all orders with status Returned in March 2026",
        "expected_tool": "query_orders",
    },
    {
        "id": 19,
        "query": "What data is stored in the products table?",
        "expected_tool": "lookup_schema",
    },
    {
        "id": 20,
        "query": "Which product category had abnormal revenue last quarter?",
        "expected_tool": "detect_anomaly",
    },
]


def get_expected_tool(query: str):
    """Look up expected tool for a query. Returns None if not a benchmark query."""
    q_lower = query.strip().lower()
    for entry in ROUTING_GROUND_TRUTH:
        if entry["query"].strip().lower() == q_lower:
            return entry["expected_tool"]
    return None

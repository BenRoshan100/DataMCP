"""
Orchestrator Layer — First LLM call.
Sends user question + tool registry to LLM via Euron API (OpenAI-compatible).
Returns: tool name + arguments, or AmbiguousQueryResponse.
"""

import os
import json
from typing import Union

from dotenv import load_dotenv
from openai import OpenAI

from src.schemas.models import AmbiguousQueryResponse
from src.mcp_server import get_tool_descriptions

load_dotenv()

client = OpenAI(
    api_key=os.getenv("EURON_API_KEY"),
    base_url="https://api.euron.one/api/v1/euri",
)
MODEL = "gpt-4.1"

SYSTEM_PROMPT = """You are an ecommerce analytics tool router. Your job is to select the correct tool and construct valid arguments for the user's question.

You have access to these tools for querying an ecommerce database:
{tool_descriptions}

RULES:
1. Select the SINGLE most appropriate tool for the question.
2. Construct valid arguments matching the tool's input schema.
3. If the question is ambiguous, unclear, or cannot be answered by any tool, respond with a JSON object:
   {{"type": "clarification_needed", "message": "your clarification question", "suggestions": ["suggestion 1", "suggestion 2"]}}
4. Date context: The database contains orders from October 2025 to March 2026. "Last month" means March 2026. "Last quarter" means January-March 2026 (Q1 2026).
5. Customer segments are: Premium, Regular, New, Churned.
6. Product categories are: Electronics, Clothing, Home & Kitchen, Books, Sports, Beauty, Toys.
7. Order statuses are: Delivered, Shipped, Processing, Cancelled, Returned.
8. Payment methods are: Credit Card, Debit Card, UPI, Net Banking, COD, Wallet.
9. For questions about totals, averages, counts, or rates (revenue, AOV, return rate), use get_summary_stats.
10. For questions about individual order records, use query_orders.
11. For questions about table structure or available fields, use lookup_schema.
12. For questions about unusual patterns or outliers, use detect_anomaly.

EXAMPLES:
1. User: "What was the total revenue by segment last month?"
   Tool: get_summary_stats
   Arguments: metric=total_revenue, group_by=segment, date_from=2026-03-01, date_to=2026-03-31

2. User: "Show me all cancelled orders from Premium customers in the Books category."
   Tool: query_orders
   Arguments: status=Cancelled, segment=Premium, category=Books

3. User: "What fields are available in the customers table?"
   Tool: lookup_schema
   Arguments: table_name=customers

4. User: "Show me the data."
   Type: clarification_needed
   Message: "Your question is too broad. Could you specify what you'd like to see?"
   Suggestions: ["Total revenue metrics for a specific period", "Individual orders with specific filters", "Unusual patterns or anomalies in the data"]

5. User: "How many orders were placed last month?"
   Tool: get_summary_stats
   Arguments: metric=order_count, date_from=2026-03-01, date_to=2026-03-31
   Note: This asks for a COUNT (aggregate), not individual records, so use get_summary_stats not query_orders.
"""


def _format_tool_descriptions() -> str:
    descs = get_tool_descriptions()
    lines = []
    for d in descs:
        props = d["input_schema"].get("properties", {})
        params = ", ".join(f"{k}: {v.get('type', 'any')}" for k, v in props.items())
        lines.append(f"- {d['name']}({params}): {d['description']}")
    return "\n".join(lines)


def _build_openai_tools() -> list[dict]:
    """Build OpenAI-format tool definitions from our registry."""
    descs = get_tool_descriptions()
    tools = []
    for d in descs:
        schema = dict(d["input_schema"])
        schema.pop("title", None)
        tools.append({
            "type": "function",
            "function": {
                "name": d["name"],
                "description": d["description"],
                "parameters": schema,
            },
        })
    return tools


def orchestrate(question: str) -> Union[dict, AmbiguousQueryResponse]:
    """
    Send user question to Euron API for tool routing.
    Returns either:
      - {"tool_name": str, "arguments": dict} on success
      - AmbiguousQueryResponse if the question can't be routed
    """
    tool_desc_text = _format_tool_descriptions()
    system = SYSTEM_PROMPT.format(tool_descriptions=tool_desc_text)
    tools = _build_openai_tools()

    response = client.chat.completions.create(
        model=MODEL,
        max_tokens=1024,
        temperature=0,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": question},
        ],
        tools=tools,
        tool_choice="auto",
    )

    message = response.choices[0].message

    if message.tool_calls:
        tool_call = message.tool_calls[0]
        try:
            arguments = json.loads(tool_call.function.arguments)
        except json.JSONDecodeError:
            arguments = {}
        return {
            "tool_name": tool_call.function.name,
            "arguments": arguments,
        }

    text = (message.content or "").strip()
    if text:
        try:
            parsed = json.loads(text)
            if parsed.get("type") == "clarification_needed":
                return AmbiguousQueryResponse(
                    message=parsed.get("message", "Could you clarify your question?"),
                    suggestions=parsed.get("suggestions", []),
                )
        except (json.JSONDecodeError, KeyError):
            pass

        return AmbiguousQueryResponse(
            message=text if len(text) < 300 else "I couldn't determine which tool to use for your question.",
            suggestions=[
                "Try asking about total revenue or average order value",
                "Ask about specific orders with filters",
                "Ask about table schemas or available fields",
            ],
        )

    return AmbiguousQueryResponse(
        message="I couldn't understand your question. Could you rephrase it?",
        suggestions=[
            "What was total revenue last month?",
            "Show me Cancelled orders from Premium customers",
            "What fields does the orders table have?",
        ],
    )

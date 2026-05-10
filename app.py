"""DataMCP — Personal Analytics Assistant via MCP. Streamlit entry point."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import json
import streamlit as st
from src.ai_orchestrator import orchestrate
from src.ai_narrator import narrate_stream
from src.mcp_server import call_tool
from src.schemas.models import AmbiguousQueryResponse
from src.tools.lookup_schema import run as lookup_run
from src.schemas.models import LookupSchemaInput

from eval.evaluator import evaluate_response
from eval.benchmark_queries import ROUTING_GROUND_TRUTH
from eval.error_log import log_error

# ─── Page Config ──────────────────────────────────────────────────────────────

st.set_page_config(page_title="DataMCP", page_icon="📊", layout="wide")

# ─── Session State Init ──────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []
if "query_count" not in st.session_state:
    st.session_state.query_count = 0
if "benchmark_results" not in st.session_state:
    st.session_state.benchmark_results = None
if "benchmark_running" not in st.session_state:
    st.session_state.benchmark_running = False


# ─── Helper: Render Evaluation Panel ─────────────────────────────────────────

def render_eval_panel(eval_data: dict):
    """Render a collapsible evaluation panel below an answer."""
    if not eval_data:
        return

    with st.expander("📊 Response evaluation"):
        cols = st.columns(3)

        # Tool routing
        with cols[0]:
            ts = eval_data.get("tool_selection")
            if ts and ts["score"] is not None:
                icon = "✓" if ts["score"] == 1.0 else "✗"
                color = "green" if ts["score"] == 1.0 else "red"
                st.markdown(f"**Tool routing** &nbsp; :{color}[{icon} {ts['selected']}]")
                if ts["score"] == 0.0:
                    st.caption(f"Expected: {ts['expected']}")
            elif ts:
                st.markdown(f"**Tool routing** &nbsp; {ts['selected']}")
                st.caption("Not a benchmark query")
            else:
                st.markdown("**Tool routing** &nbsp; —")

        # Groundedness
        with cols[1]:
            gs = eval_data.get("groundedness")
            if gs:
                badge_colors = {"High": "green", "Medium": "orange", "Low": "red"}
                color = badge_colors.get(gs["confidence"], "gray")
                st.markdown(
                    f"**Groundedness** &nbsp; {gs['matched']}/{gs['total']} numbers verified "
                    f"&nbsp; :{color}[{gs['confidence']}]"
                )
            else:
                st.markdown("**Groundedness** &nbsp; —")

        # Completeness
        with cols[2]:
            cs = eval_data.get("completeness")
            if cs and cs["score"] >= 0:
                score_colors = {3: "green", 2: "orange", 1: "red", 0: "red"}
                color = score_colors.get(cs["score"], "gray")
                st.markdown(f"**Completeness** &nbsp; :{color}[{cs['score']}/3]")
                st.caption(cs.get("reason", ""))
            elif cs:
                st.markdown("**Completeness** &nbsp; evaluation failed")
            else:
                st.markdown("**Completeness** &nbsp; —")


# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("📊 DataMCP")
    st.caption("Ecommerce Analytics Assistant via MCP")
    st.divider()

    # Schema Explorer
    st.subheader("Schema Explorer")
    for table in ["customers", "products", "orders", "order_items"]:
        with st.expander(f"📋 {table}"):
            try:
                schema = lookup_run(LookupSchemaInput(table_name=table))
                st.caption(f"{schema.row_count:,} rows")
                for col in schema.columns:
                    samples = ", ".join(col.sample_values[:3])
                    st.markdown(
                        f"**{col.name}** `{col.type}`  \n"
                        f"<small style='color: gray;'>{samples}</small>",
                        unsafe_allow_html=True,
                    )
            except Exception as e:
                st.error(f"Error loading schema: {e}")

    st.divider()

    # Benchmark Panel
    st.subheader("Benchmark Panel")

    if st.session_state.benchmark_results:
        results = st.session_state.benchmark_results
        correct = sum(1 for r in results if r["correct"])
        total = len(results)
        st.metric("Routing Accuracy", f"{correct}/{total}")

        # Results table
        for r in results:
            icon = "✓" if r["correct"] else "✗"
            color = "green" if r["correct"] else "red"
            with st.container():
                st.markdown(
                    f":{color}[{icon}] **Q{r['id']}**: {r['query'][:50]}..."
                    if len(r["query"]) > 50
                    else f":{color}[{icon}] **Q{r['id']}**: {r['query']}"
                )
                if not r["correct"]:
                    st.caption(f"Expected: {r['expected']} | Got: {r['actual']}")

        if results:
            st.caption(f"Last run: {st.session_state.get('benchmark_timestamp', 'N/A')}")
    else:
        st.caption("No benchmarks run yet")

    if st.button("🚀 Run all benchmarks", use_container_width=True, disabled=st.session_state.benchmark_running):
        st.session_state.benchmark_running = True
        st.rerun()

    st.divider()

    if st.button("🗑️ Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.query_count = 0
        st.rerun()

# ─── Benchmark Runner (runs after rerun if triggered) ────────────────────────

if st.session_state.benchmark_running:
    progress_bar = st.progress(0, text="Running benchmarks...")
    results = []
    total = len(ROUTING_GROUND_TRUTH)

    for i, entry in enumerate(ROUTING_GROUND_TRUTH):
        progress_bar.progress((i + 1) / total, text=f"Benchmark {i+1}/{total}: {entry['query'][:40]}...")
        try:
            result = orchestrate(entry["query"])
            if isinstance(result, AmbiguousQueryResponse):
                actual_tool = "AmbiguousQueryResponse"
            else:
                actual_tool = result["tool_name"]
        except Exception as e:
            actual_tool = f"ERROR: {e}"

        results.append({
            "id": entry["id"],
            "query": entry["query"],
            "expected": entry["expected_tool"],
            "actual": actual_tool,
            "correct": actual_tool == entry["expected_tool"],
        })

    from datetime import datetime
    st.session_state.benchmark_results = results
    st.session_state.benchmark_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    st.session_state.benchmark_running = False
    progress_bar.empty()
    st.rerun()

# ─── Main Chat Area ──────────────────────────────────────────────────────────

st.title("DataMCP — Ecommerce Analytics Assistant")
st.caption("Ask natural language questions about ecommerce orders, customers, and products. Powered by MCP + LLM.")

# ─── Starter Prompts (empty state) ────────────────────────────────────────────

STARTER_QUERIES = [
    {
        "label": "🔍 Top orders",
        "query": "Show me the top 10 highest value orders last month",
        "tool": "query_orders",
    },
    {
        "label": "❌ Cancelled orders",
        "query": "List all cancelled orders from Premium customers in Q1 2026",
        "tool": "query_orders",
    },
    {
        "label": "📊 Revenue by category",
        "query": "What was total revenue by product category in March 2026?",
        "tool": "get_summary_stats",
    },
    {
        "label": "📈 Monthly trend",
        "query": "How did order count change month over month?",
        "tool": "get_summary_stats",
    },
    {
        "label": "⚠️ Anomaly detection",
        "query": "Were there any unusual months in total revenue?",
        "tool": "detect_anomaly",
    },
    {
        "label": "🗂️ Schema lookup",
        "query": "What fields are available in the orders table?",
        "tool": "lookup_schema",
    },
]

if not st.session_state.messages:
    st.markdown("### Try one of these questions:")
    cols = st.columns(3)
    for i, starter in enumerate(STARTER_QUERIES):
        with cols[i % 3]:
            if st.button(
                f"{starter['label']}\n\n{starter['query']}",
                key=f"starter_{i}",
                use_container_width=True,
            ):
                st.session_state.starter_query = starter["query"]
                st.rerun()

# ─── Render Chat History ──────────────────────────────────────────────────────

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant":
            # Tool indicator
            if msg.get("tool_name"):
                st.caption(f"→ {msg['tool_name']}")

            # Check response type
            if msg.get("response_type") == "clarification_needed":
                st.warning(msg["content"])
                if msg.get("suggestions"):
                    st.markdown("**Try one of these:**")
                    for sug in msg["suggestions"]:
                        st.markdown(f"- {sug}")

            elif msg.get("response_type") == "empty_result":
                st.info(msg["content"])
                if msg.get("suggestion"):
                    st.caption(msg["suggestion"])

            elif msg.get("response_type") == "tool_error":
                st.error(msg["content"])

            else:
                st.markdown(msg["content"])

            # Collapsible raw data
            if msg.get("raw_data"):
                with st.expander("📄 Raw tool result"):
                    st.json(msg["raw_data"])

            # Evaluation panel
            if msg.get("evaluation"):
                render_eval_panel(msg["evaluation"])
        else:
            st.markdown(msg["content"])

# ─── Chat Input ──────────────────────────────────────────────────────────────

# Handle starter query click
prompt = None
if "starter_query" in st.session_state:
    prompt = st.session_state.pop("starter_query")
else:
    prompt = st.chat_input("Ask a question about ecommerce data...")

if prompt:
    # Rate limiting
    if st.session_state.query_count >= 20:
        st.error("Session limit reached (20 queries). Please clear the conversation to continue.")
        st.stop()
    if st.session_state.query_count >= 15:
        st.warning(f"⚠️ {20 - st.session_state.query_count} queries remaining in this session.")

    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Process query
    with st.chat_message("assistant"):
        with st.spinner("Routing to the right tool..."):
            result = orchestrate(prompt)

        if isinstance(result, AmbiguousQueryResponse):
            # Ambiguous query — clarification needed
            st.warning(result.message)
            if result.suggestions:
                st.markdown("**Try one of these:**")
                for sug in result.suggestions:
                    st.markdown(f"- {sug}")

            st.session_state.messages.append({
                "role": "assistant",
                "content": result.message,
                "response_type": "clarification_needed",
                "suggestions": result.suggestions,
                "tool_name": None,
            })

        else:
            # Valid tool call
            tool_name = result["tool_name"]
            arguments = result["arguments"]

            st.caption(f"→ {tool_name}")

            with st.spinner("Querying data..."):
                tool_result = call_tool(tool_name, arguments)

            # Check for tool error
            if tool_result.get("type") == "tool_error":
                error_msg = tool_result.get("user_message", "An error occurred.")
                st.error(error_msg)
                log_error(
                    tool_name,
                    tool_result.get("error_code", "UNKNOWN"),
                    arguments,
                    error_msg,
                )
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": error_msg,
                    "response_type": "tool_error",
                    "tool_name": tool_name,
                    "raw_data": tool_result,
                })

            # Check for empty result
            elif tool_result.get("type") == "empty_result":
                msg = tool_result.get("message", "No results found.")
                suggestion = tool_result.get("suggestion", "")
                st.info(msg)
                if suggestion:
                    st.caption(suggestion)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": msg,
                    "response_type": "empty_result",
                    "suggestion": suggestion,
                    "tool_name": tool_name,
                    "raw_data": tool_result,
                })

            else:
                # Check if query returned empty records
                records = tool_result.get("records", None)
                rows = tool_result.get("rows", None)
                is_empty = (
                    (records is not None and len(records) == 0)
                    or (rows is not None and len(rows) == 0)
                    or tool_result.get("total_count", 1) == 0
                )

                if is_empty:
                    msg = "No data found matching your query."
                    suggestion = "Try broadening your filters — wider date range, different segment, or fewer constraints."
                    st.info(msg)
                    st.caption(suggestion)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": msg,
                        "response_type": "empty_result",
                        "suggestion": suggestion,
                        "tool_name": tool_name,
                        "raw_data": tool_result,
                    })
                else:
                    # Narrate the result (streamed)
                    narrative = st.write_stream(
                        narrate_stream(prompt, tool_name, tool_result)
                    )

                    with st.expander("📄 Raw tool result"):
                        st.json(tool_result)

                    # Run evaluation
                    with st.spinner("Evaluating response..."):
                        eval_data = evaluate_response(
                            question=prompt,
                            tool_name=tool_name,
                            tool_result=tool_result,
                            narrative=narrative,
                        )

                    render_eval_panel(eval_data)

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": narrative,
                        "response_type": "success",
                        "tool_name": tool_name,
                        "raw_data": tool_result,
                        "evaluation": eval_data,
                    })

        st.session_state.query_count += 1

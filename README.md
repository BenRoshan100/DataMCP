# DataMCP — Ecommerce Analytics Assistant via MCP

> Natural language interface to ecommerce order data, built on Model Context Protocol (MCP).

**[Live Demo](#) | [Blog Case Study](#)**

![Demo GIF placeholder](docs/demo.gif)

---

## Why This Is Interesting

- **MCP from scratch** — MCP server implemented using the `mcp` Python SDK, not a framework wrapper. Four typed tools with explicit input/output schemas.
- **Live evaluation layer** — Every response is scored on tool routing accuracy, answer groundedness, and completeness (LLM-as-Judge). Scores are visible in the UI.
- **Graceful failure modes** — Ambiguous queries get clarification cards. Empty results suggest broader filters. Tool errors are logged and surfaced cleanly.

---

## Architecture

```
User (Streamlit UI)
       │
       ▼ natural language question
┌─────────────────────────┐
│   Orchestrator Layer    │   ← LLM API (gpt-4.1 via Euron, temperature=0)
│   (ai_orchestrator.py)  │     Receives: question + tool registry
│                         │     Produces: tool call (name + arguments)
└──────────┬──────────────┘
           │ structured tool call
           ▼
┌─────────────────────────┐
│    MCP Server           │   ← mcp Python SDK (FastMCP)
│    (mcp_server.py)      │     Routes call to correct tool handler
│                         │     Returns typed Pydantic response
└──────────┬──────────────┘
           │ typed result
           ▼
┌─────────────────────────┐
│   Tool Handlers         │   ← Pure Python + SQLite queries
│   (tools/*.py)          │     query_orders, get_summary_stats,
│                         │     lookup_schema, detect_anomaly
└──────────┬──────────────┘
           │ structured data
           ▼
┌─────────────────────────┐
│   Narrator Layer        │   ← LLM API (second call, streamed)
│   (ai_narrator.py)      │     Receives: tool result + original question
│                         │     Produces: plain English answer
└──────────┬──────────────┘
           │ natural language answer
           ▼
┌─────────────────────────┐
│   Evaluator Layer       │   ← Python + LLM-as-Judge
│   (eval/evaluator.py)   │     Scores: tool accuracy, groundedness,
│                         │     completeness
└──────────┬──────────────┘
           │ answer + scores
           ▼
      Streamlit UI
```

**Key design principle:** The LLM never touches the database. Python handles all data retrieval and computation. The LLM has two jobs: (1) decide which tool to call, (2) narrate the result.

---

## Tool Registry

| Tool | Purpose | Input | Output |
|---|---|---|---|
| `query_orders` | Retrieve filtered order records | date range, segment, category, status, payment_method, city, limit | records list, total count, filters applied |
| `get_summary_stats` | Compute aggregate metrics | metric name, group_by, date range, segment | grouped rows with metric values and sample sizes |
| `lookup_schema` | Introspect table structure | table name | columns with types and sample values |
| `detect_anomaly` | Flag statistical outliers | metric, group_by, z-score threshold | anomaly records with z-scores and direction |

### Available Metrics (`get_summary_stats`)

`total_revenue` · `avg_order_value` · `order_count` · `return_rate` · `cancellation_rate` · `avg_discount`

### Anomaly Metrics (`detect_anomaly`)

`daily_revenue` · `order_count` · `return_rate` — grouped by `order_month`, `segment`, `city`, or `category`

---

## Evaluation Results

Each conversation turn is scored on three dimensions:

| Dimension | Method | Example Score |
|---|---|---|
| **Tool routing** | Compare selected tool against ground truth for 20 benchmark queries | ✓ `get_summary_stats` (correct) |
| **Groundedness** | Extract numbers from tool result and narrative, compute overlap | 4/4 numbers verified [High] |
| **Completeness** | LLM-as-Judge scores 0–3 on whether the answer addresses the question | 3/3 "Fully answers with segment breakdown" |

### Benchmark Accuracy — 17/20 (85%)

| # | Query | Expected | Result |
|---|---|---|---|
| 1 | What was total revenue last month? | get_summary_stats | PASS |
| 2 | How many orders did Premium customers place in Q1 2026? | get_summary_stats | PASS |
| 3 | What is the average order value by segment? | get_summary_stats | PASS |
| 4 | Show me orders above ₹5,000 in March 2026 | query_orders | PASS |
| 5 | List all cancelled orders from New customers | query_orders | PASS |
| 6 | What was the return rate last month? | get_summary_stats | PASS |
| 7 | Show me Electronics orders paid via UPI | query_orders | PASS |
| 8 | What columns does the customers table have? | lookup_schema | PASS |
| 9 | What fields are available in the order_items table? | lookup_schema | PASS |
| 10 | What are the possible values for the segment column? | lookup_schema | PASS |
| 11 | Were there any unusual months in total revenue? | detect_anomaly | PASS |
| 12 | Any segments with anomalously high cancellation rates? | detect_anomaly | PASS |
| 13 | Are there cities with abnormally low order counts? | detect_anomaly | PASS |
| 14 | How did MTU change month over month? | get_summary_stats | FAIL |
| 15 | What percentage of orders were returned in February 2026? | get_summary_stats | PASS |
| 16 | Show the top 10 highest value orders overall | query_orders | PASS |
| 17 | What was the avg discount rate last quarter? | get_summary_stats | PASS |
| 18 | List all orders with status Returned | query_orders | PASS |
| 19 | What is the average AMB band distribution across users? | lookup_schema | FAIL |
| 20 | Which experiment had the highest metric value? | query_orders | FAIL |

**Failure notes:** Q14 — "MTU" not recognized as a metric alias. Q19 — "AMB band" too vague for router. Q20 — "experiment" biased router toward schema lookup.

---

## Dataset

Synthetic ecommerce dataset (`data/ecommerce.db`) — generated locally via `scripts/seed_db.py`:

| Table | Rows | Description |
|---|---|---|
| `customers` | 5,000 | 4 segments (Premium, Regular, New, Churned), 10 Indian cities |
| `products` | 500 | 7 categories (Electronics, Clothing, Home & Kitchen, Books, Sports, Beauty, Toys) |
| `orders` | ~120,000 | 182 days (Oct 2025 – Mar 2026), realistic seasonal patterns |
| `order_items` | ~300,000 | Line items linking orders to products |

Generated deterministically with seed 42.

---

## How to Run Locally

```bash
# 1. Clone
git clone https://github.com/BenRoshan100/DataMCP.git
cd DataMCP

# 2. Install dependencies (requires Python 3.10+)
pip install -r requirements.txt

# 3. Set API key
echo "EURON_API_KEY=your_key_here" > .env

# 4. Seed the database (required — not committed to repo)
python scripts/seed_db.py

# 5. Run
streamlit run app.py
```

> **Note:** The database file (`data/ecommerce.db`, ~85 MB) is not committed to the repo. Run `seed_db.py` once to generate it. Generation takes ~30 seconds and is fully deterministic.

---

## How to Deploy (Render)

1. Push to GitHub
2. Create a new Web Service on Render
3. Set environment variable: `EURON_API_KEY`
4. Build command: `pip install -r requirements.txt && python scripts/seed_db.py`
5. Start command: `streamlit run app.py --server.port=8501 --server.address=0.0.0.0 --server.headless=true`

Or use the included `Dockerfile` (add `RUN python scripts/seed_db.py` after the pip install step).

---

## Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| Database | SQLite (generated locally, not committed) |
| MCP | `mcp` Python SDK (FastMCP) |
| LLM | Euron API (gpt-4.1, OpenAI-compatible) |
| Data validation | Pydantic v2 |
| Evaluation | Python + LLM-as-Judge |
| Data seeding | Faker + Pandas |

---

## Project Structure

```
DataMCP/
├── app.py                         # Streamlit entry point
├── .env                           # API key (gitignored)
├── .gitignore
├── requirements.txt
├── Dockerfile
├── data/
│   └── ecommerce.db               # Generated by seed_db.py (gitignored)
├── src/
│   ├── mcp_server.py              # MCP server: registers tools, routes calls
│   ├── ai_orchestrator.py         # LLM call 1: question → tool call
│   ├── ai_narrator.py             # LLM call 2: tool result → narrative (streamed)
│   ├── db.py                      # SQLite connection helpers
│   ├── tools/
│   │   ├── query_orders.py
│   │   ├── get_summary_stats.py
│   │   ├── lookup_schema.py
│   │   └── detect_anomaly.py
│   └── schemas/
│       └── models.py              # All Pydantic input/output schemas
├── eval/
│   ├── evaluator.py               # 3 scorers: routing, groundedness, completeness
│   ├── benchmark_queries.py       # 20 benchmark queries + ground truth
│   └── error_log.py               # Tool error logger
└── scripts/
    └── seed_db.py                 # Deterministic database seeder
```

---

## What I Learned

Building DataMCP reinforced that the value of MCP isn't the protocol itself — it's the discipline it imposes. Defining typed input/output schemas for every tool forced clarity about what each tool does and doesn't do. The LLM's job became simpler because the tool boundaries were sharp: "pick one of four tools, fill in the parameters." This is a pattern that scales — add a fifth tool and the system doesn't need restructuring.

The evaluation layer was the most instructive part. Groundedness scoring — checking whether the LLM's narrative numbers match the tool result numbers — caught subtle hallucinations early. The LLM-as-Judge completeness scorer was surprisingly consistent once the rubric was tight. Showing evaluation scores in the UI changes the conversation from "does this work?" to "how well does this work?", which is the right question for production AI systems.

---

*Built by Ben Roshan D as part of the GenAI Project portfolio (Project 2 of 5).*

# DataMCP — Personal Analytics Assistant via MCP
## Product Requirements Document

**Version:** 1.0  
**Date:** April 2026  
**Owner:** Ben Roshan D  
**Classification:** Public portfolio project — deploy and showcase  
**Status:** Pre-build — ready for Claude Code scaffolding  
**Exit plan position:** GenAI Project 2 (Weeks 5–8)  
**Portfolio sequence:** VerdictAI → UPI Propensity API → FinRAG → **DataMCP** → UnderwriteAI

---

## 1. Problem Statement

Analysts spend hours writing SQL queries and wrangling data for questions that could be answered in seconds. The rise of LLMs creates a new possibility: natural language as the interface to structured data. But most demos of "chat with your data" are shallow — they work only for trivial questions, break on edge cases, and fail silently.

**DataMCP** is a public portfolio project that demonstrates a production-grade implementation of the Model Context Protocol (MCP), the 2025–2026 standard for connecting LLMs to external tools and data sources. A user asks a natural language question. The LLM translates it into a tool call. The tool queries a fintech-domain SQLite database. The result is narrated as a structured, grounded answer.

The distinguishing feature is not the chat interface — it is the **architecture**: explicit tool routing, structured output schemas, graceful error handling, and a live evaluation layer that scores every response.

---

## 2. Goals

| Goal | Metric |
|---|---|
| Demonstrate MCP from scratch | MCP server implemented without a framework wrapper |
| Cover tool use / function calling | ≥3 distinct tool types: SQL query, aggregation, schema lookup |
| Show structured output discipline | Every tool response is a typed Pydantic schema |
| Handle failure gracefully | Ambiguous queries, missing data, and tool errors each produce informative responses |
| Ship a live demo | Deployed URL accessible without login, loads under 5 seconds |
| Produce shipped artifacts | GitHub README, architecture diagram, blog case study |

---

## 3. Non-Goals

- Not a general-purpose SQL chatbot — domain is fintech analytics only
- Not a BI tool replacement — no dashboards, no charts beyond basic inline tables
- No user authentication or multi-tenancy
- No connection to real production databases — uses a seeded synthetic dataset
- No automated trading or financial advice
- No connection to real bank APIs (FinAdvisor handles that separately and privately)

---

## 4. What Makes This a Portfolio Project, Not a Tutorial

Most "chat with your database" demos on GitHub use a single tool: `run_sql`. The LLM writes a query, the tool executes it, the result is pasted back. This is a thin wrapper, not an architecture.

DataMCP is different in four ways:

**1. Multiple specialised tools, not one generic one.**  
A `query_transactions` tool for transactional data. A `get_summary_stats` tool for aggregates. A `lookup_schema` tool for schema introspection. A `detect_anomaly` tool for outlier flagging. Each tool has a typed input schema and a typed output schema. The LLM must choose the right tool and construct valid arguments.

**2. Structured output discipline.**  
Every tool returns a Pydantic model, not raw JSON or a string. This forces the LLM to produce well-formed inputs and makes outputs type-safe and testable.

**3. Live evaluation layer.**  
Every response is scored on three dimensions: tool selection accuracy, answer groundedness, and response completeness. Scores are shown in the UI. This is the thing that makes the project look like production thinking, not a weekend hack.

**4. Graceful failure modes.**  
Ambiguous query → the system asks a clarifying question rather than hallucinating. Missing data → "No transactions found for that period" with a structured empty response. Tool error → logged, surfaced to user with a fallback message. Nothing crashes silently.

---

## 5. Domain and Dataset

### 5.1 Domain

Fintech analytics: a synthetic UPI transaction dataset modeled on Ben's Kotak 811 domain knowledge. This makes the demo domain-relevant and adds depth to interview conversations.

### 5.2 Synthetic Dataset — `fintech.db`

A seeded SQLite database with four tables. The dataset should be realistic enough to support interesting queries: seasonal patterns, segment differences, reward redemption rates, anomalies.

#### `transactions`
```sql
CREATE TABLE transactions (
    id TEXT PRIMARY KEY,
    user_id TEXT,
    txn_date DATE,
    txn_month TEXT,                   -- 'YYYY-MM' for easy grouping
    amount REAL,
    category TEXT,                    -- UPI_P2P, UPI_P2M, Billpay, Referral
    merchant TEXT,
    status TEXT,                      -- SUCCESS, FAILED, PENDING
    reward_earned REAL DEFAULT 0,
    is_rewarded INTEGER DEFAULT 0,    -- 0 or 1
    segment TEXT                      -- Elite, Aspiring, MassHighTier, MassLowTier
);
```

#### `users`
```sql
CREATE TABLE users (
    user_id TEXT PRIMARY KEY,
    segment TEXT,
    amb_band TEXT,                    -- <1K, 1-5K, 5K+
    vintage_months INTEGER,
    city TEXT,
    kyc_status TEXT                   -- FullKYC, MinKYC
);
```

#### `rewards`
```sql
CREATE TABLE rewards (
    reward_id TEXT PRIMARY KEY,
    user_id TEXT,
    txn_id TEXT,
    reward_type TEXT,                 -- Cashback, BLNT, Voucher
    amount REAL,
    status TEXT,                      -- Pending, Redeemed, Expired
    issued_date DATE,
    redeemed_date DATE
);
```

#### `experiments`
```sql
CREATE TABLE experiments (
    experiment_id TEXT PRIMARY KEY,
    name TEXT,
    variant TEXT,                     -- Control, Treatment
    user_id TEXT,
    start_date DATE,
    end_date DATE,
    metric TEXT,
    metric_value REAL
);
```

**Seed parameters:**
- 10,000 users across 4 segments
- 180 days of transaction history
- Realistic seasonal pattern: month-end spikes, weekday/weekend differences
- BLNT rate ~25% of rewarded transactions (matching Kotak 811 reality)
- 3 completed experiments in the experiments table

**Seed script:** `scripts/seed_db.py` — deterministic with a fixed random seed so the demo is reproducible.

---

## 6. MCP Architecture

### 6.1 What MCP Is (for the README)

Model Context Protocol is an open standard that defines how LLMs connect to external tools and data sources. Instead of writing a custom integration for every tool, MCP provides a standard interface: the LLM sends a structured tool call, the MCP server executes it, the result returns as a typed response.

DataMCP implements an MCP server from scratch (using the `mcp` Python SDK) rather than relying on a higher-level framework. This is intentional — it demonstrates understanding of the protocol, not just ability to use a wrapper.

### 6.2 Tool Registry

Four tools registered with the MCP server. Each tool has a name, description (used by the LLM to select it), input schema, and output schema.

---

#### Tool 1: `query_transactions`

**Purpose:** Retrieve filtered transaction records.

**When the LLM calls this:** User asks about specific transactions — by date, segment, category, merchant, or status.

**Input schema:**
```python
class QueryTransactionsInput(BaseModel):
    start_date: Optional[str] = None       # YYYY-MM-DD
    end_date: Optional[str] = None
    segment: Optional[str] = None          # Elite | Aspiring | MassHighTier | MassLowTier
    category: Optional[str] = None         # UPI_P2P | UPI_P2M | Billpay | Referral
    merchant: Optional[str] = None
    status: Optional[str] = None           # SUCCESS | FAILED | PENDING
    limit: int = 20
```

**Output schema:**
```python
class TransactionRecord(BaseModel):
    id: str
    user_id: str
    txn_date: str
    amount: float
    category: str
    merchant: str
    status: str
    reward_earned: float
    segment: str

class QueryTransactionsOutput(BaseModel):
    records: List[TransactionRecord]
    total_count: int
    query_applied: dict
    warning: Optional[str] = None         # e.g. "Limit reached — more records exist"
```

---

#### Tool 2: `get_summary_stats`

**Purpose:** Compute aggregate metrics over a dataset slice.

**When the LLM calls this:** User asks about totals, averages, counts, trends — "How much did Elite users transact last month?", "What's the average reward per user?"

**Input schema:**
```python
class GetSummaryStatsInput(BaseModel):
    metric: str                            # total_txn_value | avg_txn_value | txn_count |
                                           # rewarded_user_pct | avg_reward_per_user |
                                           # blnt_rate | redemption_rate
    group_by: Optional[str] = None         # segment | category | txn_month | city
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    segment: Optional[str] = None
```

**Output schema:**
```python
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
```

---

#### Tool 3: `lookup_schema`

**Purpose:** Return the schema of a table. Used when the LLM needs to understand what columns exist before constructing a query.

**When the LLM calls this:** User asks something where the LLM isn't sure which fields to use — this is the introspection tool.

**Input schema:**
```python
class LookupSchemaInput(BaseModel):
    table_name: str    # transactions | users | rewards | experiments
```

**Output schema:**
```python
class ColumnInfo(BaseModel):
    name: str
    type: str
    sample_values: List[str]    # 3 example values from the table

class LookupSchemaOutput(BaseModel):
    table_name: str
    columns: List[ColumnInfo]
    row_count: int
```

---

#### Tool 4: `detect_anomaly`

**Purpose:** Flag statistical outliers in a metric time series.

**When the LLM calls this:** User asks "are there any unusual patterns?", "what months had abnormal transaction volumes?", "any segments behaving oddly?"

**Input schema:**
```python
class DetectAnomalyInput(BaseModel):
    metric: str           # total_txn_value | txn_count | reward_payout
    group_by: str         # txn_month | segment | city
    threshold_z: float = 2.0    # Z-score threshold
```

**Output schema:**
```python
class AnomalyRecord(BaseModel):
    group_label: str
    metric_value: float
    z_score: float
    direction: str    # HIGH | LOW

class DetectAnomalyOutput(BaseModel):
    metric: str
    anomalies: List[AnomalyRecord]
    baseline_mean: float
    baseline_std: float
    method: str       # Always "z_score" — Python computes, LLM narrates
```

---

### 6.3 System Architecture

```
User (Streamlit UI)
       │
       ▼ natural language question
┌─────────────────────────┐
│   Orchestrator Layer    │   ← Claude API (claude-sonnet-4-20250514)
│   (ai_orchestrator.py)  │     Receives: question + tool registry
│                         │     Produces: tool call (name + arguments)
└──────────┬──────────────┘
           │ structured tool call
           ▼
┌─────────────────────────┐
│    MCP Server           │   ← mcp Python SDK
│    (mcp_server.py)      │     Routes call to correct tool handler
│                         │     Returns typed Pydantic response
└──────────┬──────────────┘
           │ typed result
           ▼
┌─────────────────────────┐
│   Tool Handlers         │   ← Pure Python + SQLite queries
│   (tools/*.py)          │     query_transactions, get_summary_stats,
│                         │     lookup_schema, detect_anomaly
└──────────┬──────────────┘
           │ structured data
           ▼
┌─────────────────────────┐
│   Narrator Layer        │   ← Claude API (second call)
│   (ai_narrator.py)      │     Receives: tool result + original question
│                         │     Produces: plain English answer
└──────────┬──────────────┘
           │ natural language answer
           ▼
┌─────────────────────────┐
│   Evaluator Layer       │   ← Evaluation logic (eval/evaluator.py)
│                         │     Scores: tool accuracy, groundedness,
│                         │     completeness — Python + LLM-as-Judge
└──────────┬──────────────┘
           │ answer + scores
           ▼
      Streamlit UI
```

**Critical design principle:** The LLM never touches the database. Python handles all data retrieval and computation. The LLM has two jobs: (1) decide which tool to call and with what arguments, (2) narrate the result in plain English. This is the same principle applied in Oracle and the UPI Propensity API — LLMs write narrative around pre-computed values.

---

## 7. Evaluation Layer

This is the feature that makes DataMCP stand out. Every response is scored on three dimensions.

### 7.1 Tool Selection Accuracy

Compares the tool the LLM selected against a ground-truth routing table for 20 benchmark queries (e.g. "How many transactions last month?" should always route to `get_summary_stats`, not `query_transactions`).

```python
ROUTING_GROUND_TRUTH = {
    "total transactions last month": "get_summary_stats",
    "show me transactions above 5000": "query_transactions",
    "what columns does rewards have": "lookup_schema",
    "any unusual months": "detect_anomaly",
    # ... 16 more
}

def score_tool_selection(query: str, selected_tool: str) -> float:
    expected = ROUTING_GROUND_TRUTH.get(normalize(query))
    if expected is None:
        return None   # Unknown query — skip
    return 1.0 if selected_tool == expected else 0.0
```

**Displayed as:** "Tool routing: Correct / Incorrect" with the expected vs actual tool names.

### 7.2 Answer Groundedness

Checks whether the numbers in the LLM's narrative match the numbers in the tool result. Uses a lightweight extractor to pull numeric values from both.

```python
def score_groundedness(tool_result: dict, narrative: str) -> float:
    result_numbers = extract_numbers(tool_result)
    narrative_numbers = extract_numbers(narrative)
    if not result_numbers:
        return 1.0   # No numbers to verify
    matched = len(result_numbers & narrative_numbers)
    return matched / len(result_numbers)
```

**Displayed as:** "Groundedness: X/Y numbers verified" with a confidence badge (High / Medium / Low).

### 7.3 Response Completeness (LLM-as-Judge)

A lightweight second LLM call that scores whether the narrative answered the user's actual question.

```python
COMPLETENESS_PROMPT = """
You are an evaluator. A user asked: "{question}"
The system responded: "{narrative}"
Score the response on completeness from 0 to 3:
3 = Fully answers the question with all relevant context
2 = Answers the core question but misses secondary details
1 = Partially answers — some key information missing
0 = Does not answer the question
Return only a JSON object: {"score": N, "reason": "one sentence"}
"""
```

**Displayed as:** A score badge (0–3) and a one-line reason.

### 7.4 Evaluation Display in UI

Each conversation turn shows a collapsible evaluation panel below the answer:

```
▼ Response evaluation
  Tool routing     ✓ get_summary_stats (correct)
  Groundedness     4/4 numbers verified  [High]
  Completeness     3/3  "Fully answers with segment breakdown"
```

---

## 8. Failure Handling

Three explicit failure modes, each with a defined response.

### 8.1 Ambiguous Query

**Trigger:** The LLM cannot determine a valid tool call from the query — missing required filters, unclear intent.

**Response:**
```python
class AmbiguousQueryResponse(BaseModel):
    type: str = "clarification_needed"
    message: str      # Plain English: "Which time period do you mean — last month, last quarter, or all time?"
    suggestions: List[str]   # 2-3 example clarified versions of the query
```

**UI display:** A yellow card with the message and clickable suggestion buttons. Clicking a suggestion re-submits it as a new query.

### 8.2 No Data Found

**Trigger:** Tool executes successfully but returns zero results.

**Response:**
```python
class EmptyResultResponse(BaseModel):
    type: str = "empty_result"
    query_applied: dict     # Exact filters used
    message: str            # "No transactions found for Elite segment in March 2025"
    suggestion: str         # "Try broadening the date range or removing the segment filter"
```

### 8.3 Tool Execution Error

**Trigger:** Database query fails, malformed SQL, unexpected data type.

**Response:**
```python
class ToolErrorResponse(BaseModel):
    type: str = "tool_error"
    tool_name: str
    error_code: str     # QUERY_FAILED | INVALID_ARGUMENT | TIMEOUT
    user_message: str   # Non-technical description
    logged: bool = True # Always True — error is written to error_log table
```

---

## 9. Feature Specification

### 9.1 Chat Interface

The primary view. Full-width, clean chat layout.

**Each conversation turn displays:**
- User message (right-aligned)
- Tool call indicator: `[→ get_summary_stats]` shown in muted text before the answer
- LLM narrative answer
- Evaluation panel (collapsible, collapsed by default)
- Data table (collapsible, collapsed by default) — shows raw tool result

**Session state:**
- Message history persisted in `st.session_state` for the duration of the browser session
- "Clear conversation" button resets history
- No cross-session persistence needed — this is a demo, not a product

### 9.2 Benchmark Panel (Sidebar)

A sidebar section showing the 20 benchmark queries and their current routing accuracy.

**Displays:**
- Overall routing accuracy: X/20 correct
- Per-query table: query text | expected tool | last result (✓/✗/—)
- "Run all benchmarks" button — runs all 20 queries headlessly and updates the table
- Last run timestamp

**Why this matters for interviews:** It shows you think about evaluation as a first-class concern, not an afterthought.

### 9.3 Schema Explorer (Sidebar)

A compact view of all four tables: column names, types, and sample values. Always visible so users understand what data the system has access to.

### 9.4 Example Queries (Starter Prompts)

Displayed on app load in the empty chat area — clickable cards that pre-populate the input.

**Six starter queries grouped by tool:**
```
query_transactions:
  "Show me the top 10 transactions above ₹5,000 last month"
  "List all FAILED transactions for Elite users in Q1 2026"

get_summary_stats:
  "What was the average reward per user by segment in March 2026?"
  "How did transaction volume change month over month?"

detect_anomaly:
  "Were there any unusual months in total transaction value?"

lookup_schema:
  "What fields are available in the rewards table?"
```

---

## 10. Tech Stack

| Layer | Technology | Reason |
|---|---|---|
| UI | Streamlit | Fast to build, no frontend overhead, easy deploy |
| Database | SQLite (local file, deployed with app) | Zero infrastructure, queryable, portable |
| MCP | `mcp` Python SDK | Official SDK — demonstrates protocol knowledge, not just wrapper usage |
| LLM | Claude API (`claude-sonnet-4-20250514`) | Tool use + structured output support |
| Data validation | Pydantic v2 | Typed schemas for all tool inputs and outputs |
| Evaluation | Python + Claude API (LLM-as-Judge) | Evaluation as first-class feature |
| Data seeding | `faker` + `pandas` | Reproducible, realistic synthetic dataset |
| Deployment | Render (or Railway) | Free tier, Docker-compatible, matches existing portfolio |

---

## 11. File Structure

```
datamcp/
├── app.py                         # Streamlit entry point
├── .env                           # ANTHROPIC_API_KEY (gitignored)
├── .gitignore
├── requirements.txt
├── Dockerfile                     # For Render deployment
│
├── data/
│   └── fintech.db                 # Seeded SQLite database (committed to repo)
│
├── src/
│   ├── mcp_server.py              # MCP server: registers tools, routes calls
│   ├── ai_orchestrator.py         # First LLM call: question → tool call
│   ├── ai_narrator.py             # Second LLM call: tool result → narrative
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── query_transactions.py
│   │   ├── get_summary_stats.py
│   │   ├── lookup_schema.py
│   │   └── detect_anomaly.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── models.py              # All Pydantic input/output schemas
│   └── db.py                      # SQLite connection, query helpers
│
├── eval/
│   ├── evaluator.py               # Tool accuracy, groundedness, completeness scorers
│   ├── benchmark_queries.py       # 20 benchmark queries + ground truth routing
│   └── error_log.py               # Tool error logger
│
└── scripts/
    └── seed_db.py                 # Generates fintech.db deterministically
```

---

## 12. Build Phases

Four phases across approximately 4 weeks. Each phase has acceptance criteria before proceeding.

---

### Phase 0 — Setup (Day 0, ~1 session)

**Tasks:**
- [ ] Create project directory + virtual environment
- [ ] Install: `streamlit mcp anthropic pydantic pandas faker python-dotenv`
- [ ] Create directory structure
- [ ] Create `.env` with `ANTHROPIC_API_KEY` placeholder
- [ ] Create `.gitignore` (must include `.env`, `__pycache__`, `*.pyc`)
- [ ] Verify `streamlit hello` runs

**Acceptance:** `streamlit run app.py` shows "DataMCP — coming soon" placeholder.

---

### Phase 1 — Data Layer (Week 1, ~2 sessions)

**Goal:** Database seeded, schemas defined, all four tools working in isolation.

#### Session 1 — Seed + schemas + tools
- [ ] `scripts/seed_db.py` — generates `fintech.db` with all 4 tables, realistic data, fixed seed
- [ ] `src/schemas/models.py` — all Pydantic input/output models
- [ ] `src/db.py` — SQLite connection, parameterised query helper, no raw string formatting
- [ ] `src/tools/query_transactions.py` — implements tool, returns `QueryTransactionsOutput`
- [ ] `src/tools/get_summary_stats.py` — implements tool, returns `GetSummaryStatsOutput`
- [ ] `src/tools/lookup_schema.py` — implements tool, returns `LookupSchemaOutput`
- [ ] `src/tools/detect_anomaly.py` — Z-score computation in Python, returns `DetectAnomalyOutput`

**Acceptance:** Each tool can be called directly in Python and returns a valid Pydantic model. Run `python -c "from src.tools.query_transactions import run; print(run({}))"` — no errors.

#### Session 2 — MCP server
- [ ] `src/mcp_server.py` — registers all 4 tools with the MCP SDK, routes incoming tool calls to correct handler
- [ ] Input validation: if LLM passes invalid arguments, return `ToolErrorResponse` rather than crash
- [ ] Unit test: call each tool via the MCP server interface (not directly) — all 4 return valid typed responses

**Acceptance:** MCP server can be started. All 4 tools callable via the MCP protocol. Invalid inputs return structured errors, not Python exceptions.

**Phase 1 acceptance:** All 4 tools working through MCP server. Data layer complete.

---

### Phase 2 — LLM Integration (Week 2, ~2 sessions)

**Goal:** End-to-end question → tool call → narrative working.

#### Session 3 — Orchestrator + narrator
- [ ] `src/ai_orchestrator.py` — sends user question + tool registry to Claude API, parses tool call response, handles ambiguous queries with `AmbiguousQueryResponse`
- [ ] `src/ai_narrator.py` — sends tool result + original question to Claude API, returns narrative string
- [ ] Failure handling: ambiguous query → clarification response; empty result → `EmptyResultResponse`; tool error → `ToolErrorResponse`

**Test queries to verify before Session 4:**
- "What was total transaction value last month?" → routes to `get_summary_stats`, returns a number
- "Show me Elite transactions above ₹1000" → routes to `query_transactions`, returns records
- "Anything unusual about transaction volumes?" → routes to `detect_anomaly`
- "What fields are in the users table?" → routes to `lookup_schema`
- "Blah blah blah" → returns `AmbiguousQueryResponse`

**Acceptance:** All 5 test queries produce correct tool routing and coherent narratives.

#### Session 4 — Streamlit UI
- [ ] `app.py` — full chat interface with sidebar (schema explorer + benchmark panel stub)
- [ ] Message history in `st.session_state`
- [ ] Tool call indicator shown before each answer
- [ ] Ambiguous/empty/error responses each render as distinct UI cards
- [ ] 6 starter prompt cards displayed on empty state
- [ ] "Clear conversation" button

**Acceptance:** Full chat flow works end-to-end in the browser. All 3 failure modes render correctly.

**Phase 2 acceptance:** Live chat working, all failure modes handled, UI complete.

---

### Phase 3 — Evaluation Layer (Week 3, ~2 sessions)

**Goal:** Evaluation panel live and benchmark runner working.

#### Session 5 — Evaluators
- [ ] `eval/evaluator.py` — all 3 scorers implemented: tool routing accuracy, groundedness, completeness (LLM-as-Judge)
- [ ] `eval/benchmark_queries.py` — 20 benchmark queries + ground truth routing table
- [ ] Evaluation runs after every conversation turn, results stored in `st.session_state`

**Acceptance:** After any query, the evaluation panel shows all 3 scores. Scores are deterministic for the same query.

#### Session 6 — Benchmark runner
- [ ] "Run all benchmarks" button in sidebar runs all 20 benchmark queries headlessly
- [ ] Results update the benchmark table (✓/✗ per query)
- [ ] Overall routing accuracy displayed as X/20
- [ ] `eval/error_log.py` — logs tool errors to a local SQLite table for inspection

**Acceptance:** Benchmark runner completes all 20 queries without error. Accuracy score matches manual verification for at least 17/20 queries.

**Phase 3 acceptance:** Evaluation layer live. Benchmark runner working. Error logging active.

---

### Phase 4 — Deployment and Polish (Week 4, ~2 sessions)

**Goal:** Deployed live, README complete, blog case study drafted.

#### Session 7 — Deployment
- [ ] `Dockerfile` — containerises the app with SQLite DB baked in
- [ ] Deploy to Render (or Railway) — set `ANTHROPIC_API_KEY` as environment variable
- [ ] Verify live URL works end-to-end
- [ ] Add rate limiting: max 20 queries per session to control API cost
- [ ] Smoke test all 6 starter prompts on the live URL

**Acceptance:** Live URL accessible. All 6 starter prompts return correct answers. Session rate limit enforced.

#### Session 8 — Documentation and artifacts
- [ ] `README.md` — problem → architecture diagram (ASCII or linked image) → demo GIF → tool descriptions → evaluation results table → how to run locally
- [ ] Architecture diagram (Excalidraw or similar) showing the two-LLM pipeline
- [ ] Demo GIF recorded (3 queries: normal, anomaly detection, ambiguous)
- [ ] Case study doc (600 words) — written for museeduben.art.blog

**Acceptance:** README renders correctly on GitHub. GIF plays. Case study draft complete.

**Phase 4 acceptance:** Live, documented, and portfolio-ready.

---

### Phase dependency graph

```
Phase 0 (Setup)
   └──> Phase 1 (Data Layer)
           └──> Phase 2 (LLM Integration)
                   └──> Phase 3 (Evaluation)
                           └──> Phase 4 (Deployment)
```

### Session summary

| Phase | Sessions | Count | Cumulative |
|---|---|---|---|
| 0 — Setup | Setup | 1 | 1 |
| 1 — Data Layer | 1, 2 | 2 | 3 |
| 2 — LLM Integration | 3, 4 | 2 | 5 |
| 3 — Evaluation | 5, 6 | 2 | 7 |
| 4 — Deployment | 7, 8 | 2 | 9 |

**Core build = 9 sessions across 4 weeks.**

---

## 13. Three Shipped Artifacts

Every portfolio project ships with three artifacts on completion day.

### 13.1 GitHub README

Structure:
1. One-line description + live demo link + demo GIF
2. "Why this is interesting" — 3 bullet points (MCP implementation, evaluation layer, graceful failure handling)
3. Architecture diagram
4. Tool registry table (name, purpose, input/output schemas)
5. Evaluation results table (benchmark accuracy, sample groundedness scores)
6. How to run locally (5 commands)
7. "What I learned" — 2 paragraphs

### 13.2 Live Demo URL

Deployed on Render. Accessible without login. Loads in under 5 seconds.

The 6 starter prompts are the demo path — design them to show MCP's range in one session.

### 13.3 Blog Case Study

600-word case study for museeduben.art.blog. Structure:
1. The problem you set out to solve (2 paragraphs)
2. The key architectural decision and why (1 paragraph)
3. What surprised you in the build (1 paragraph)
4. Link to GitHub + live demo

---

## 14. GenAI Topics Covered

As per exit plan Appendix B:

| Topic | How DataMCP covers it |
|---|---|
| MCP (Model Context Protocol) | Core architecture — server implemented from scratch |
| Tool use / function calling | 4 tools with typed schemas, LLM selects and constructs arguments |
| Structured outputs | All tool responses are Pydantic models |
| Agentic AI | Two-step LLM pipeline: orchestrator → narrator |
| Prompt engineering | Tool registry descriptions, narrator prompt, evaluator prompt |
| LLM-as-Judge evaluation | Completeness scorer |

---

## 15. Claude Code Instructions

Paste this entire PRD into Claude Code and use the session prompts below.

### Environment setup

```bash
mkdir datamcp && cd datamcp
python -m venv venv && source venv/bin/activate

pip install streamlit mcp anthropic pydantic pandas faker python-dotenv

touch .env
# Add: ANTHROPIC_API_KEY=your_key_here

mkdir -p data src/tools src/schemas eval scripts pages

# Verify
streamlit hello
```

### Session prompts — use in order

**Session 1 — Seed + schemas + tools:**
```
I am building DataMCP, a portfolio project demonstrating MCP (Model Context Protocol). Here is the full PRD: [paste PRD]

Start with Phase 1, Session 1:
1. Create scripts/seed_db.py — generates data/fintech.db with all 4 tables using the schema in PRD Section 5.2. Use faker + pandas. Fixed random seed (42). 10,000 users, 180 days of transaction history.
2. Create src/schemas/models.py — all Pydantic v2 input/output schemas from PRD Section 6.2.
3. Create src/db.py — SQLite connection, parameterised query helper.
4. Create all 4 tool files: src/tools/query_transactions.py, get_summary_stats.py, lookup_schema.py, detect_anomaly.py. Each takes its typed input model and returns its typed output model. detect_anomaly computes Z-scores in Python.
Do not proceed to the MCP server yet. Get each tool returning valid data first.
```

**Session 2 — MCP server:**
```
Phase 1, Session 2. All 4 tools return valid typed responses when called directly.
1. Create src/mcp_server.py — register all 4 tools with the mcp Python SDK. Route incoming tool calls to the correct handler. Return ToolErrorResponse on invalid inputs rather than raising exceptions.
Verify all 4 tools are callable through the MCP interface.
```

**Session 3 — Orchestrator + narrator:**
```
Phase 2, Session 3. MCP server routing all 4 tools correctly.
1. Create src/ai_orchestrator.py — sends user question + tool registry descriptions to Claude API (claude-sonnet-4-20250514). Parses tool call from response. Returns AmbiguousQueryResponse if the LLM cannot determine a valid tool call.
2. Create src/ai_narrator.py — sends tool result + original question to Claude API. Returns plain English narrative. Never invents numbers not in the tool result.
Test these 5 queries manually and fix failures before Session 4:
- "What was total transaction value last month?" → get_summary_stats
- "Show Elite transactions above 1000 rupees" → query_transactions
- "Any unusual months in transaction volume?" → detect_anomaly
- "What fields does the users table have?" → lookup_schema
- "blah blah unrecognisable" → AmbiguousQueryResponse
```

**Session 4 — Streamlit UI:**
```
Phase 2, Session 4. End-to-end question → tool → narrative working.
Create app.py — full Streamlit chat interface:
- Message history in st.session_state
- Tool call indicator shown in muted text before each answer (e.g. "→ get_summary_stats")
- Ambiguous queries render as yellow clarification cards with suggestion buttons
- Empty results and tool errors each have distinct UI cards (not error tracebacks)
- Sidebar: schema explorer showing all 4 tables and their columns
- Empty state: 6 starter prompt cards (the 6 queries from PRD Section 9.4)
- "Clear conversation" button in sidebar
```

**Session 5 — Evaluators:**
```
Phase 3, Session 5. Full chat UI working.
1. Create eval/evaluator.py — implement all 3 scorers from PRD Section 7:
   - tool_selection_accuracy: compare selected tool against ROUTING_GROUND_TRUTH for 20 benchmark queries
   - groundedness: extract numbers from tool result and narrative, return match ratio
   - completeness: LLM-as-Judge call using the prompt in PRD Section 7.3
2. Create eval/benchmark_queries.py — 20 benchmark queries + ground truth routing table
3. Wire evaluation into app.py: after each conversation turn, run all 3 scorers and show results in a collapsible panel below the answer.
```

**Session 6 — Benchmark runner:**
```
Phase 3, Session 6. Evaluation panel live.
1. Add "Run all benchmarks" button to sidebar — runs all 20 benchmark queries headlessly, updates a results table showing ✓/✗ per query and overall accuracy score.
2. Create eval/error_log.py — log tool errors to a SQLite table with timestamp, tool_name, error_code, raw_input.
```

**Session 7 — Deployment:**
```
Phase 4, Session 7.
1. Create Dockerfile — Python 3.11, installs requirements.txt, copies src/ and data/fintech.db, runs streamlit on port 8501.
2. Add session rate limiting in app.py: max 20 queries per browser session. Show a warning at 15, block at 20 with a "session limit reached" message.
Deployment to Render: set ANTHROPIC_API_KEY as environment variable, expose port 8501.
```

**Session 8 — README + artifacts:**
```
Phase 4, Session 8.
1. Write README.md using the structure from PRD Section 13.1. Include ASCII architecture diagram. Add a table of all 4 tools with their input/output schemas. Add an evaluation results table with the benchmark accuracy score and 3 sample groundedness scores.
2. I will record the demo GIF manually. Leave a placeholder in the README.
```

### Claude Code rules for this project

- **LLM never queries the database.** LLMs decide which tool to call. Python executes the query. LLM narrates the result. This is non-negotiable.
- **All tool inputs and outputs are Pydantic models.** No raw dicts passed between layers.
- **Every failure mode returns a typed response.** Never let an exception propagate to the UI unhandled.
- **SQL uses parameterised queries only.** No string formatting into SQL — this is a demo, not a production app, but the pattern must be correct.
- **Two Claude API calls per conversation turn maximum.** One for orchestration (tool selection), one for narration. The evaluator's LLM-as-Judge call is a third — but it runs asynchronously and does not block the response.
- **`fintech.db` is committed to the repository.** It is synthetic data with no PII. The seed script generates it deterministically. Interviewers should be able to clone and run without any setup.

---

## Appendix A — Benchmark Query Set

20 queries with ground truth tool routing.

| # | Query | Expected Tool |
|---|---|---|
| 1 | What was total transaction value last month? | get_summary_stats |
| 2 | How many transactions did Elite users do in Q1 2026? | get_summary_stats |
| 3 | What is the average reward per user by segment? | get_summary_stats |
| 4 | Show me transactions above ₹5,000 in March 2026 | query_transactions |
| 5 | List all FAILED transactions for Mass High Tier users | query_transactions |
| 6 | What was the BLNT rate last month? | get_summary_stats |
| 7 | Show me Billpay transactions from Elite users | query_transactions |
| 8 | What columns does the rewards table have? | lookup_schema |
| 9 | What fields are available in the experiments table? | lookup_schema |
| 10 | What are the possible values for the segment column? | lookup_schema |
| 11 | Were there any unusual months in total transaction volume? | detect_anomaly |
| 12 | Any segments with anomalously high reward payouts? | detect_anomaly |
| 13 | Are there cities with abnormally low transaction counts? | detect_anomaly |
| 14 | How did MTU change month over month? | get_summary_stats |
| 15 | What percentage of users were rewarded in February 2026? | get_summary_stats |
| 16 | Show the top 10 highest value transactions overall | query_transactions |
| 17 | What was the reward redemption rate last quarter? | get_summary_stats |
| 18 | List all transactions with status PENDING | query_transactions |
| 19 | What is the average AMB band distribution across users? | lookup_schema |
| 20 | Which experiment had the highest metric value? | query_transactions |

---

## Appendix B — Monthly API Cost Estimate

| Call type | Tokens (in) | Tokens (out) | Per session (20 queries) |
|---|---|---|---|
| Orchestrator | ~800 | ~150 | 16K in / 3K out |
| Narrator | ~1,200 | ~300 | 24K in / 6K out |
| Evaluator (LLM-as-Judge) | ~400 | ~100 | 8K in / 2K out |
| **Total per session** | | | 48K in / 11K out |

At `claude-sonnet-4-20250514` pricing ($3/M input, $15/M output):  
- 48K input tokens → $0.14  
- 11K output tokens → $0.17  
- **~$0.31 per full 20-query session**

With Render's free tier and rate limiting at 20 queries per session, a demo getting 50 sessions/month costs ~$15. Manageable.

---

*PRD v1.0 — April 2026. Single source of truth for DataMCP build. Paste into Claude Code to begin.*
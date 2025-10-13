# 🧭 Step 2 — Text-to-SQL Orchestration Overview

This document explains how the **Step 2 Policy Layer** in our system converts **natural language questions** into **validated SQL queries**, including **clarification** and **repair** steps.

The goal:  
- Understand **how components interact**  
- Follow the flow from **user input → drafted SQL**  
- Make it easy for new developers to navigate the codebase.

---

## ⚙️ High-Level Architecture
```
[ Client UI ]
        │
        ▼
[ /chat/turn API ]
        │
        ▼
┌────────────────────┐
│ Step2Policy │ ← Main orchestrator
│ (agent/policy.py) │
└────────────────────┘
        │
        ├─ classify_intent
        ├─ retrieve schema
        ├─ plan with LLM
        ├─ validate plan
        ├─ build SQL
        ├─ canonicalize + repair
        └─ clarify (if needed)
```


---

## 🧠 Core Components

| Component | Role | Location | Description |
|-----------|------|-----------|-------------|
| **Intent Classifier** | Determines whether the question is about schema metadata, text-to-SQL, or needs clarification | `agent/intent.py` | Quick LLM check — allows short-circuiting simple metadata queries |
| **Retriever** | Pulls relevant schema chunks (tables, columns, FKs) from vector store | `rag/retriever.py` | Ensures planning happens on the right subset of schema |
| **Planner** | Converts natural language into a structured **plan** (tables, columns, joins, filters) | `agent/planner.py` | Produces structured plan JSON — not SQL yet |
| **Validator** | Checks if the plan references valid tables & columns | `agent/planner.py` | Ensures planner didn’t hallucinate names |
| **SQL Builder** | Deterministically turns a valid plan into SQL | `agent/sql_build.py` | No LLM involved here — ensures stable output |
| **Canonicalizer** | Fixes small typos (e.g., `OrderDate` → `order_date`) | `agent/canonicalize.py` | Uses catalog + fuzzy matching |
| **Repair Loop** | Uses LLM to fix SQL if tables/columns are still wrong | `agent/sql_repair.py` | Bounded retries with explicit diff feedback |
| **Clarifier** | If all else fails, asks a targeted clarifying question | `agent/clarify_from_diff.py` | Keeps interaction loop clean |
| **Schema Tool** | Loads schema catalog and formats it | `tools/schema_tool.py` | Single source of truth for valid table/column names |

---

## 📊 Query Flows

### 1. Schema Metadata Query

For simple schema questions like:

> “How many tables are in the database?”

**Flow**:
```
Client → POST /chat/turn
        ↓
Intent classifier → SCHEMA_META
        ↓
Policy → schema_tool.list_tables()
        ↓
Return answer (no LLM planner)
```


✅ **Response**:
```json
{
  "type": "schema_meta",
  "answer": "Tables (8): orders, customers, products, ...",
  "hits": []
}
```
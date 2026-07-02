# AnalyticsQL Compiler

A complete **Analytics IDE** with a real C compiler pipeline, PyQt6 GUI, machine learning, voice input, and export to PDF/Excel.

---

## Architecture

```
Natural Language / Custom Query
        ↓
C Compiler Pipeline (compiler.exe)
  Lexer → Parser → AST → Semantic Analyzer
  → SQL Generator → Optimizer → Explainer
        ↓           (JSON output)
Python Orchestrator (query_engine.py)
        ↓
SQLite Execution → ML Engine (forecast/anomaly)
        ↓
PyQt6 IDE (app.py)
  Dataset Explorer | Query Editor | AI Assistant
  AST Viewer | SQL Console | KPI Dashboard
  Charts | History | Favorites | Voice Panel
```

---

## Quick Start

### 1. Build the C Compiler (Windows / MSYS2)

```batch
build.bat
```

Or manually in MSYS2:
```bash
cd compiler
make
```

### 2. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 3. Launch the IDE

```bash
python -m gui.app
```

---

## Voice Input Setup (Vosk)

1. Download a Vosk model from https://alphacephei.com/vosk/models  
   Recommended: `vosk-model-small-en-us-0.15` (40MB)
2. Unzip it to: `models/vosk_model/`
3. Click **🎙 Start Listening** in the Voice panel

---

## Query Language Reference

### Basic SELECT
```sql
SELECT region, SUM(amount) FROM sales GROUP BY region ORDER BY SUM(amount) DESC;
```

### JOIN
```sql
SELECT customer_name, SUM(amount)
FROM sales
JOIN customers ON sales.customer_id = customers.id
GROUP BY customer_name
ORDER BY SUM(amount) DESC
LIMIT 10;
```

### WHERE + HAVING
```sql
SELECT region, AVG(amount)
FROM sales
WHERE year = 2024
GROUP BY region
HAVING AVG(amount) > 1000;
```

### Forecast
```sql
FORECAST SUM(amount) FROM sales BY month FOR NEXT 6 MONTHS;
```

### Anomaly Detection
```sql
ANOMALY DETECT amount FROM sales;
```

### KPI
```sql
KPI total_revenue = SUM(amount);
```

### Natural Language (AI Panel)
```
Show top 10 customers by total sales
Average revenue by region in 2025
Forecast next 12 months
Detect anomalies in amount
```

---

## Project Structure

```
analyticsql_agent_full/
├── compiler/          ← Pure C compiler (lexer→parser→AST→sql_gen)
│   ├── compiler.h     ← Master header (all types/structs)
│   ├── lexer.c        ← Tokenizer (60+ token types)
│   ├── ast.c          ← AST node ops + Graphviz DOT output
│   ├── parser.c       ← Recursive-descent parser
│   ├── semantic.c     ← Schema-aware validator + Levenshtein
│   ├── sql_generator.c← AST → SQL emitter
│   ├── optimizer.c    ← Index advisor + query explainer + chart rec
│   ├── natural_language.c ← NL → analytics query
│   ├── levenshtein.c  ← Edit distance for spell correction
│   ├── main.c         ← CLI entry point (outputs JSON)
│   └── Makefile
├── gui/               ← PyQt6 IDE
│   ├── app.py         ← Main window (1600+ lines)
│   ├── query_engine.py← Pipeline orchestrator
│   ├── database_loader.py ← Multi-table DB loader
│   ├── export_engine.py   ← PDF (reportlab) + Excel (openpyxl)
│   ├── syntax_highlighter.py
│   ├── theme_manager.py   ← 4 QSS themes
│   ├── history_manager.py
│   └── favorites_manager.py
├── analytics/         ← ML & chart engines
│   ├── chart_engine.py    ← Auto-recommend charts (dark theme)
│   ├── insight_engine.py  ← KPI extraction
│   ├── suggestion_engine.py
│   ├── forecast_engine.py ← MA + linear + exp smoothing
│   └── ml_engine.py       ← Anomaly (z-score) + k-means
├── datasets/          ← Sample data (200-row sales, customers, products)
├── history/           ← JSON query history
├── favorites/         ← .qry bookmark files
├── config/            ← theme.cfg, app.cfg
├── exports/           ← PDF, Excel, chart PNG, AST DOT/PNG
├── models/            ← Vosk voice model (user downloads)
├── database/          ← SQLite analytics.db
├── requirements.txt
└── build.bat
```

---

## Features

| Feature | Status |
|---------|--------|
| Real C lexer (60+ tokens) | ✅ |
| Recursive-descent parser | ✅ |
| AST with Graphviz visualization | ✅ |
| Semantic analysis + Levenshtein corrections | ✅ |
| Dynamic SQL generator | ✅ |
| Query optimizer advisor | ✅ |
| Natural language to query | ✅ |
| PyQt6 multi-panel IDE | ✅ |
| Syntax highlighting | ✅ |
| Schema-aware autocomplete | ✅ |
| Drag-and-drop dataset loading | ✅ |
| CSV / Excel / JSON / SQLite loading | ✅ |
| KPI dashboard cards | ✅ |
| Auto-recommend charts (bar/line/pie/scatter) | ✅ |
| Forecast (linear/MA/exp smoothing) | ✅ |
| Anomaly detection (z-score) | ✅ |
| PDF export (reportlab) | ✅ |
| Excel export (openpyxl) | ✅ |
| Query history (JSON, searchable) | ✅ |
| Favorites (.qry files) | ✅ |
| 4 Themes (Dark/Light/Hacker/Blue) | ✅ |
| Voice input (Vosk offline) | ✅ |
| SQL console (edit + re-run) | ✅ |
| Multi-table JOINs | ✅ |
| FORECAST / ANOMALY / PREDICT / KPI keywords | ✅ |

---

## Sample Queries to Try

```sql
-- 1. Sales by region
SELECT region, SUM(amount) FROM sales GROUP BY region ORDER BY SUM(amount) DESC;

-- 2. Monthly trend
SELECT month, SUM(amount) FROM sales WHERE year = 2025 GROUP BY month;

-- 3. Top customers (JOIN)
SELECT customer_name, SUM(amount)
FROM sales JOIN customers ON sales.customer_id = customers.id
GROUP BY customer_name ORDER BY SUM(amount) DESC LIMIT 10;

-- 4. Forecast
FORECAST SUM(amount) FROM sales BY month FOR NEXT 6 MONTHS;

-- 5. Anomaly detection
ANOMALY DETECT amount FROM sales;
```

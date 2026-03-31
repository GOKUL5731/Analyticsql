# AnalyticsQL Agent

AnalyticsQL Agent is a desktop analytics assistant that compiles natural language analytics questions into SQL and executes them on SQLite.

## Implemented modules

- `analyticsql_agent/data`: dataset loading, cleaning, schema detection, and session save/load.
- `analyticsql_agent/analytics`: chart selection, insights, suggestions, outlier detection, and correlation matrix helpers.
- `analyticsql_agent/gui`: PyQt6 main window and widget placeholders.
- `analyticsql_agent/compiler`: a lightweight C pipeline (lexer → parser → semantic analyzer → SQL generator).

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python analyticsql_agent/gui/main_window.py
```

## Compile C backend

```bash
gcc analyticsql_agent/compiler/main.c analyticsql_agent/compiler/lexer.c analyticsql_agent/compiler/parser.c analyticsql_agent/compiler/semantic.c analyticsql_agent/compiler/codegen.c -o analyticsql_compiler
./analyticsql_compiler
```

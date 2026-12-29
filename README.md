# AnalyticsQL

A desktop workbench for exploring structured data. A C compiler converts supported query patterns into SQL. The Python layer imports tabular data, runs read-only queries and renders charts, forecasts and reports.

[Compiler](compiler) · [Forecasting](analytics/forecast_engine.py) · [Tests](test_dataset_pipeline.py)

## Run locally

Use Python in a virtual environment on Windows with Visual Studio 2022 Build Tools. Start with the CSV files under datasets.

```powershell
python -m pip install -r requirements.txt
.\compiler\build-msvc.cmd
python -m unittest test_dataset_pipeline
.\start_ide.bat
```

## Evaluation and limits

The test suite checks import collisions, write rejection, chart traces, forecast values on a linear series and spreadsheet exports. Forecast bands describe residual variation and require validation on new data.

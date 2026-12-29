import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from pandas.errors import DatabaseError
from gui import database_loader as loader


class DatasetPipeline(unittest.TestCase):
    def test_forecast_chart_and_interval(self):
        import os
        import pandas as pd
        import numpy as np
        from analytics.forecast_engine import run_forecast
        from PyQt6.QtWidgets import QApplication
        from gui.app import ChartCanvas

        series = [2, 4, 6, 8]
        result = run_forecast(series, 2)
        np.testing.assert_allclose(result["forecast"], [10, 12])
        for method in ("moving_average", "exponential"):
            other = run_forecast(series, 2, method)
            for lo, value, hi in zip(other["lower"], other["forecast"], other["upper"]):
                self.assertLessEqual(lo, value)
                self.assertLessEqual(value, hi)
        frame = pd.DataFrame({"month": list("ABCDEF"), "sales": series + result["forecast"],
                              "is_forecast": [False]*4 + [True]*2,
                              "lower": [None]*4 + result["lower"], "upper": [None]*4 + result["upper"]})
        with patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"):
            app = QApplication.instance() or QApplication([])
            canvas = ChartCanvas()
            try:
                canvas.render({"query_type": "forecast", "df": frame})
                app.processEvents()
                axes = canvas.fig.axes[0]
                self.assertEqual([line.get_label() for line in axes.lines], ["Historical", "Forecast"])
                np.testing.assert_allclose(axes.lines[1].get_ydata(), [10, 12])
                self.assertEqual(len(axes.collections), 1)
            finally:
                canvas.close()

    def test_export_preserves_literals_and_empty_results(self):
        import pandas as pd
        from openpyxl import load_workbook
        from gui import export_engine as export
        with tempfile.TemporaryDirectory() as folder, patch.object(export, "EXPORT_DIR", folder):
            frame = pd.DataFrame({"item": ["=1+1", "<row>"], "qty": [2, None]})
            for data in (frame, frame.head(0)):
                book = load_workbook(export.export_excel(data))
                self.assertEqual(book.active.max_row, len(data) + 1)
                if len(data):
                    self.assertEqual(book.active["A2"].data_type, "s")
                    self.assertEqual(book.active["A2"].value, "=1+1")
                    self.assertIsNone(book.active["B3"].value)
                book.close()
                report = export.export_pdf(data, title="A & B <tag>", explanation="<img> & text")
                self.assertTrue(Path(report).read_bytes().startswith(b"%PDF"))

    def test_csv_query_and_collision_handling(self):
        with tempfile.TemporaryDirectory() as folder:
            csv = Path(folder) / "sales.csv"
            csv.write_text("sale price,sale-price\n31,40\n12,8\n")
            with patch.object(loader, "DB_PATH", str(Path(folder) / "data.db")):
                _, columns, _ = loader.load_dataset(str(csv))
                self.assertEqual(columns, ["sale_price", "sale_price_2"])
                with self.assertRaises(DatabaseError):
                    loader.execute_sql("DELETE FROM sales")
                self.assertEqual(loader.execute_sql("SELECT SUM(sale_price) FROM sales").iloc[0, 0], 43)

    def test_import_table_with_spaces(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.db"
            conn = sqlite3.connect(source)
            conn.execute('CREATE TABLE "customer history" (total INTEGER)')
            conn.close()
            with patch.object(loader, "DB_PATH", str(Path(folder) / "data.db")):
                self.assertEqual(loader.load_dataset(str(source))[1], ["total"])

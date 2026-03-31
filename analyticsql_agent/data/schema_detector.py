import pandas as pd


class SchemaDetector:
    def detect(self, df: pd.DataFrame) -> dict:
        schema = {
            "columns": [],
            "numeric": [],
            "categorical": [],
            "date": [],
        }

        for col in df.columns:
            dtype = str(df[col].dtype)
            schema["columns"].append({"name": col, "type": dtype})
            if "int" in dtype or "float" in dtype:
                schema["numeric"].append(col)
            elif "datetime" in dtype:
                schema["date"].append(col)
            else:
                schema["categorical"].append(col)
        return schema

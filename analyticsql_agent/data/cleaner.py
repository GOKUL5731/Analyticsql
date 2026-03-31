import pandas as pd


class DataCleaner:
    def summarize_missing(self, df: pd.DataFrame) -> pd.Series:
        return df.isnull().sum()

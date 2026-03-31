class CorrelationEngine:
    def matrix(self, df):
        return df.corr(numeric_only=True)

from scipy.stats import zscore


class OutlierEngine:
    def detect(self, df, metric: str, threshold: float = 3.0):
        z = zscore(df[metric].astype(float), nan_policy="omit")
        return df[abs(z) > threshold]

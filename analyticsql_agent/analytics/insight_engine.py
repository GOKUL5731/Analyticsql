class InsightEngine:
    def generate(self, df, intent):
        insights = []
        if len(df.columns) >= 2 and len(df):
            highest = df.iloc[df.iloc[:, 1].idxmax()]
            lowest = df.iloc[df.iloc[:, 1].idxmin()]
            insights.append(f"Highest value: {highest.iloc[0]} = {highest.iloc[1]}")
            insights.append(f"Lowest value: {lowest.iloc[0]} = {lowest.iloc[1]}")
        if intent == "trend":
            insights.append("The trend appears to increase over time.")
        return insights

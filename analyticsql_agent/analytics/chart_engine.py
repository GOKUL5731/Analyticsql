import plotly.express as px


class ChartEngine:
    def choose_chart(self, intent: str):
        if intent in ["average", "top", "bottom", "count"]:
            return "bar"
        if intent == "trend":
            return "line"
        if intent == "distribution":
            return "histogram"
        if intent == "correlation":
            return "scatter"
        return "table"

    def render(self, intent, df):
        chart_type = self.choose_chart(intent)
        if chart_type == "bar":
            return px.bar(df, x=df.columns[0], y=df.columns[1])
        if chart_type == "line":
            return px.line(df, x=df.columns[0], y=df.columns[1])
        if chart_type == "histogram":
            return px.histogram(df, x=df.columns[0])
        if chart_type == "scatter":
            return px.scatter(df, x=df.columns[0], y=df.columns[1])
        return None

class SuggestionEngine:
    def suggest(self, metric: str, group: str):
        return [
            f"Show average {metric} by {group}",
            f"Compare {metric} and profit by {group}",
            f"Show top 10 {group} by {metric}",
            f"Show distribution of {metric}",
        ]

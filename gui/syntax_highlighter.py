"""
syntax_highlighter.py — QSyntaxHighlighter for the AnalyticsQL language.
Highlights: keywords, functions, strings, numbers, comments, operators.
"""
import re
from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QSyntaxHighlighter, QTextCharFormat, QColor, QFont


def _fmt(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    if bold:
        fmt.setFontWeight(QFont.Weight.Bold)
    if italic:
        fmt.setFontItalic(True)
    return fmt


class AnalyticsHighlighter(QSyntaxHighlighter):
    """Syntax highlighter for AnalyticsQL queries."""

    KEYWORDS = [
        "SELECT", "FROM", "WHERE", "JOIN", "ON", "GROUP", "BY", "ORDER",
        "HAVING", "LIMIT", "AS", "AND", "OR", "NOT", "IN", "LIKE", "IS",
        "NULL", "DISTINCT", "ASC", "DESC", "INNER", "LEFT", "RIGHT",
        "OUTER", "FULL", "UNION", "WITH", "CASE", "WHEN", "THEN", "ELSE", "END",
        "LOAD", "FORECAST", "PREDICT", "ANOMALY", "DETECT", "TREND", "NEXT",
        "MONTHS", "YEARS", "USING", "FOR", "CHART", "KPI", "CLASSIFY",
        "INTO", "CLUSTER", "SHOW", "TOP",
    ]

    FUNCTIONS = [
        "SUM", "AVG", "COUNT", "MIN", "MAX",
        "YEAR", "MONTH", "DAY", "COALESCE", "IFNULL",
    ]

    def __init__(self, document):
        super().__init__(document)

        kw_fmt   = _fmt("#569CD6", bold=True)   # blue keywords
        fn_fmt   = _fmt("#DCDCAA", bold=True)   # yellow functions
        str_fmt  = _fmt("#CE9178")               # orange strings
        num_fmt  = _fmt("#B5CEA8")               # green numbers
        cmt_fmt  = _fmt("#6A9955", italic=True)  # green italics comments
        op_fmt   = _fmt("#D4D4D4")               # light operators
        id_fmt   = _fmt("#9CDCFE")               # cyan identifiers (dotted)

        self._rules = []

        # Keywords (case-insensitive)
        kw_pattern = r"\b(" + "|".join(self.KEYWORDS) + r")\b"
        self._rules.append((QRegularExpression(kw_pattern, QRegularExpression.PatternOption.CaseInsensitiveOption), kw_fmt))

        # Functions
        fn_pattern = r"\b(" + "|".join(self.FUNCTIONS) + r")\s*(?=\()"
        self._rules.append((QRegularExpression(fn_pattern, QRegularExpression.PatternOption.CaseInsensitiveOption), fn_fmt))

        # table.column (qualified identifiers)
        self._rules.append((QRegularExpression(r"\b\w+\.\w+\b"), id_fmt))

        # Strings: single and double quoted
        self._rules.append((QRegularExpression(r"'[^']*'"), str_fmt))
        self._rules.append((QRegularExpression(r'"[^"]*"'), str_fmt))

        # Numbers
        self._rules.append((QRegularExpression(r"\b\d+(\.\d+)?\b"), num_fmt))

        # Line comments
        self._rules.append((QRegularExpression(r"--[^\n]*"), cmt_fmt))

        # Operators
        self._rules.append((QRegularExpression(r"[=<>!]+|[+\-*/%]"), op_fmt))

    def highlightBlock(self, text: str):
        for pattern, fmt in self._rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)

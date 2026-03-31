import sys

from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AnalyticsQL Agent")
        self.resize(1400, 900)

        central = QWidget()
        root = QVBoxLayout()

        top = QHBoxLayout()
        for label in ["Upload Dataset", "Dataset Selector", "Save Session", "Export"]:
            top.addWidget(QPushButton(label))

        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Ask any analytical question...")

        query_actions = QHBoxLayout()
        query_actions.addWidget(QPushButton("Execute"))
        query_actions.addWidget(QPushButton("Clear"))
        query_actions.addWidget(QPushButton("Suggested Queries"))

        self.sql_output = QTextEdit()
        self.result_table = QTableWidget()
        self.chart_area = QTextEdit("Chart panel placeholder")
        self.insights = QTextEdit()

        result_split = QSplitter()
        left = QWidget()
        left_layout = QVBoxLayout()
        left_layout.addWidget(QLabel("Table Results"))
        left_layout.addWidget(self.result_table)
        left.setLayout(left_layout)

        right = QWidget()
        right_layout = QVBoxLayout()
        right_layout.addWidget(QLabel("Chart"))
        right_layout.addWidget(self.chart_area)
        right.setLayout(right_layout)

        result_split.addWidget(left)
        result_split.addWidget(right)

        root.addLayout(top)
        root.addWidget(self.query_input)
        root.addLayout(query_actions)
        root.addWidget(QLabel("Generated SQL"))
        root.addWidget(self.sql_output)
        root.addWidget(result_split)
        root.addWidget(QLabel("Insights"))
        root.addWidget(self.insights)

        central.setLayout(root)
        self.setCentralWidget(central)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

# ui/sacco_overview_tab.py
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QGridLayout, QPushButton
from PyQt5.QtCore import Qt
from db.sacco_summary_engine import get_sacco_summary


class SaccoOverviewTab(QWidget):
    def __init__(self, role="Viewer"):
        super().__init__()
        self.role = role
        self.setObjectName("SaccoOverviewTab")

        # --- Layout setup ---
        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignTop)

        title = QLabel("📊 SACCO Financial Overview")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #003366; margin-bottom: 12px;")
        self.layout.addWidget(title)

        self.summary_grid = QGridLayout()
        self.layout.addLayout(self.summary_grid)

        self.refresh_btn = QPushButton("🔄 Refresh Data")
        self.refresh_btn.clicked.connect(self.refresh_data)
        self.layout.addWidget(self.refresh_btn)

        self.refresh_data()

    def refresh_data(self):
        """Reloads SACCO summary from database and updates the display."""
        summary = get_sacco_summary()

        # Clear previous grid widgets
        while self.summary_grid.count():
            item = self.summary_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        metrics = [
            ("Total Savings", summary["total_savings"]),
            ("Interest Earned", summary["interest_earned"]),
            ("Other Income", summary["other_income"]),
            ("Total Expenditures", summary["expenditures"]),
            ("Outstanding Loans", summary["outstanding_loans"]),
            ("💰 Total SACCO Value", summary["total_value"]),
            ("🏦 Money at Hand", summary["money_at_hand"]),
        ]

        for i, (label, value) in enumerate(metrics):
            label_widget = QLabel(label)
            label_widget.setStyleSheet("font-weight: bold; color: #003366;")
            value_widget = QLabel(f"{value:,.2f}")
            value_widget.setAlignment(Qt.AlignRight)

            if "Money" in label or "Value" in label:
                value_widget.setStyleSheet("font-size: 16px; color: #009900; font-weight: bold;")
            else:
                value_widget.setStyleSheet("font-size: 16px; color: #003366;")

            self.summary_grid.addWidget(label_widget, i, 0)
            self.summary_grid.addWidget(value_widget, i, 1)

    def refresh_overview(self):
        """Signal alias for other tabs (Income, Expenditures)."""
        self.refresh_data()

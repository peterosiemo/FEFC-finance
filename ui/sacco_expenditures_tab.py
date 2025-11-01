# ui/sacco_expenditures_tab.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QPushButton, QMessageBox, QComboBox
)
from PyQt5.QtCore import Qt, pyqtSignal
from db.connection import get_connection


class SaccoExpendituresTab(QWidget):
    # 🔔 Signal emitted whenever data changes
    data_updated = pyqtSignal()

    def __init__(self, role="Viewer"):
        super().__init__()
        self.role = role
        self.setObjectName("SaccoExpendituresTab")

        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignTop)

        title = QLabel("💸 SACCO Expenditures")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #660000; margin-bottom: 12px;")
        self.layout.addWidget(title)

        # --- Form Section ---
        form_layout = QHBoxLayout()

        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Description (e.g. Stationery, Transport)")

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Amount")

        self.category_input = QComboBox()
        self.category_input.addItems(["Administration", "Operations", "Maintenance", "Other"])

        self.paid_to_input = QLineEdit()
        self.paid_to_input.setPlaceholderText("Paid To")

        self.add_btn = QPushButton("➕ Add Expenditure")
        self.add_btn.clicked.connect(self.add_expenditure)
        if self.role.lower() == "viewer":
            self.add_btn.setDisabled(True)

        form_layout.addWidget(self.desc_input)
        form_layout.addWidget(self.amount_input)
        form_layout.addWidget(self.category_input)
        form_layout.addWidget(self.paid_to_input)
        form_layout.addWidget(self.add_btn)
        self.layout.addLayout(form_layout)

        # --- Table Section ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Description", "Amount", "Category", "Paid To", "Paid At"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.layout.addWidget(self.table)

        self.refresh_table()

    # --- Database Operations ---
    def refresh_table(self):
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Error", "Database connection failed.")
            return

        cursor = conn.cursor()
        cursor.execute("""
            SELECT description, amount, category, paid_to, paid_at 
            FROM sacco_expenditures ORDER BY paid_at DESC
        """)
        rows = cursor.fetchall()
        conn.close()

        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, key in enumerate(row):
                self.table.setItem(i, j, QTableWidgetItem(str(row[key])))

    def add_expenditure(self):
        desc = self.desc_input.text().strip()
        amount = self.amount_input.text().strip()
        category = self.category_input.currentText()
        paid_to = self.paid_to_input.text().strip()

        if not desc or not amount:
            QMessageBox.warning(self, "Missing Data", "Please fill in all required fields.")
            return

        try:
            amount = float(amount)
        except ValueError:
            QMessageBox.warning(self, "Invalid Input", "Amount must be a number.")
            return

        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Error", "Database connection failed.")
            return

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO sacco_expenditures (description, amount, category, paid_to)
            VALUES (%s, %s, %s, %s)
        """, (desc, amount, category, paid_to))
        conn.commit()
        conn.close()

        QMessageBox.information(self, "Success", "Expenditure record added successfully.")
        self.desc_input.clear()
        self.amount_input.clear()
        self.paid_to_input.clear()

        self.refresh_table()
        self.data_updated.emit()  # ✅ Notify overview to refresh

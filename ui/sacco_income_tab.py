# ui/sacco_income_tab.py

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox
from PyQt5.QtCore import Qt, pyqtSignal
from db.connection import get_connection

class SaccoIncomeTab(QWidget):
    # 🔔 Signal emitted whenever data is updated
    data_updated = pyqtSignal()

    def __init__(self, role="Viewer"):
        super().__init__()
        self.role = role
        self.setObjectName("SaccoIncomeTab")

        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignTop)

        title = QLabel("💰 SACCO Other Income")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #003366; margin-bottom: 12px;")
        self.layout.addWidget(title)

        # --- Form section ---
        form_layout = QHBoxLayout()

        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Description (e.g. Registration Fee)")

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Amount")

        self.category_input = QComboBox()
        self.category_input.addItems(["Registration", "Donation", "Investment", "Other"])

        self.received_from_input = QLineEdit()
        self.received_from_input.setPlaceholderText("Received From")

        self.add_btn = QPushButton("➕ Add Income")
        self.add_btn.clicked.connect(self.add_income)
        if self.role.lower() == "viewer":
            self.add_btn.setDisabled(True)

        form_layout.addWidget(self.desc_input)
        form_layout.addWidget(self.amount_input)
        form_layout.addWidget(self.category_input)
        form_layout.addWidget(self.received_from_input)
        form_layout.addWidget(self.add_btn)
        self.layout.addLayout(form_layout)

        # --- Table section ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Description", "Amount", "Category", "From", "Received At"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.layout.addWidget(self.table)

        self.refresh_table()

    # --- DB Methods ---
    def refresh_table(self):
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Error", "Database connection failed.")
            return

        cursor = conn.cursor()
        cursor.execute("""
            SELECT description, amount, category, received_from, received_at 
            FROM sacco_other_income ORDER BY received_at DESC
        """)
        rows = cursor.fetchall()
        conn.close()

        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, key in enumerate(row):
                self.table.setItem(i, j, QTableWidgetItem(str(row[key])))

    def add_income(self):
        desc = self.desc_input.text().strip()
        amount = self.amount_input.text().strip()
        category = self.category_input.currentText()
        received_from = self.received_from_input.text().strip()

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
            INSERT INTO sacco_other_income (description, amount, category, received_from)
            VALUES (%s, %s, %s, %s)
        """, (desc, amount, category, received_from))
        conn.commit()
        conn.close()

        QMessageBox.information(self, "Success", "Income record added successfully.")
        self.desc_input.clear()
        self.amount_input.clear()
        self.received_from_input.clear()

        self.refresh_table()
        self.data_updated.emit()  # ✅ Notify overview to refresh

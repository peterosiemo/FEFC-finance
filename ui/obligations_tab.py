# ui/obligations_tab.py

from PyQt5.QtWidgets import (
    QWidget, QTabWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QMessageBox, QInputDialog, QLabel, QHBoxLayout
)
import pymysql
from db.connection import get_connection
from .obligation_payments_window import ObligationPaymentsWindow


# ---------------------------
# Master Obligations Tab
# ---------------------------
class ObligationsMasterTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ObligationsMasterTab")

        layout = QVBoxLayout()

        self.title = QLabel("📌 Master Obligations")
        layout.addWidget(self.title)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Month", "Amount"])
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        btn_add = QPushButton("➕ Add Obligation")
        btn_add.clicked.connect(self.add_obligation)
        btn_delete = QPushButton("🗑️ Delete Selected")
        btn_delete.clicked.connect(self.delete_obligation)
        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_delete)
        layout.addLayout(btn_layout)

        self.setLayout(layout)
        self.load_obligations()

    def load_obligations(self):
        self.table.setRowCount(0)
        conn = get_connection()
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("SELECT * FROM obligations ORDER BY month ASC")
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(str(row["month"])))
                    self.table.setItem(i, 3, QTableWidgetItem(f"{row['amount']:.2f}"))
        finally:
            conn.close()

    def add_obligation(self):
        name, ok = QInputDialog.getText(self, "Obligation Name", "Enter obligation name:")
        if not ok or not name:
            return
        month, ok = QInputDialog.getInt(self, "Month", "Enter month (1-12):", min=1, max=12)
        if not ok:
            return
        amount, ok = QInputDialog.getDouble(self, "Amount", "Enter obligation amount:", decimals=2)
        if not ok:
            return

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO obligations (name, month, amount) VALUES (%s, %s, %s)",
                    (name, month, amount)
                )
                conn.commit()
            self.load_obligations()
        finally:
            conn.close()

    def delete_obligation(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Selection", "Please select an obligation first.")
            return
        oid = int(self.table.item(row, 0).text())
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM obligations WHERE id=%s", (oid,))
                conn.commit()
            self.load_obligations()
        finally:
            conn.close()


# ---------------------------
# Church Payments Tab
# ---------------------------
class ChurchPaymentsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ChurchPaymentsTab")

        layout = QVBoxLayout()

        self.title = QLabel("🏛️ Church Obligation Payments (Aggregated)")
        layout.addWidget(self.title)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "ID", "Church", "Obligation", "Year",
            "Max Amount", "Total Paid", "Balance"
        ])
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_add = QPushButton("💰 Add Payment")
        btn_add.clicked.connect(self.add_payment)

        btn_edit = QPushButton("✏️ Edit Selected Payment")
        btn_edit.clicked.connect(self.edit_payment)

        btn_delete = QPushButton("🗑️ Delete Selected Payment")
        btn_delete.clicked.connect(self.delete_payment)

        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_edit)
        btn_layout.addWidget(btn_delete)
        layout.addLayout(btn_layout)

        self.setLayout(layout)
        self.load_payments()

    def load_payments(self):
        """Show aggregated payments by church & obligation & year"""
        self.table.setRowCount(0)
        conn = get_connection()
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT 
                        MIN(cp.id) AS id,
                        ch.id AS church_id, ch.name AS church,
                        ob.id AS obligation_id, ob.name AS obligation,
                        ob.amount AS max_amount,
                        cp.year,
                        COALESCE(SUM(cp.amount_paid),0) AS total_paid
                    FROM church_payments cp
                    JOIN churches ch ON cp.church_id = ch.id
                    JOIN obligations ob ON cp.obligation_id = ob.id
                    GROUP BY ch.id, ob.id, cp.year
                    ORDER BY cp.year DESC, ch.name ASC, ob.month ASC
                """)
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))

                for i, row in enumerate(rows):
                    balance = float(row["max_amount"]) - float(row["total_paid"])
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["church"]))
                    self.table.setItem(i, 2, QTableWidgetItem(row["obligation"]))
                    self.table.setItem(i, 3, QTableWidgetItem(str(row["year"])))
                    self.table.setItem(i, 4, QTableWidgetItem(f"{row['max_amount']:.2f}"))
                    self.table.setItem(i, 5, QTableWidgetItem(f"{row['total_paid']:.2f}"))
                    self.table.setItem(i, 6, QTableWidgetItem(f"{balance:.2f}"))
        finally:
            conn.close()

    def add_payment(self):
        self.win = ObligationPaymentsWindow(self)
        self.win.show()

    def edit_payment(self):
        """Open selected payment in edit mode"""
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Selection", "Select a payment to edit")
            return

        pid = int(self.table.item(row, 0).text())

        conn = get_connection()
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("SELECT * FROM church_payments WHERE id=%s", (pid,))
                payment = cursor.fetchone()
                if not payment:
                    QMessageBox.warning(self, "Not Found", "Payment not found")
                    return

            self.win = ObligationPaymentsWindow(self, edit_payment=payment)
            self.win.show()

        finally:
            conn.close()

    def delete_payment(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Selection", "Select a payment to delete")
            return

        pid = int(self.table.item(row, 0).text())
        confirm = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete payment ID {pid}? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.No:
            return

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM church_payments WHERE id=%s", (pid,))
                conn.commit()
            QMessageBox.information(self, "Deleted", "Payment deleted 🗑️")
            self.load_payments()
        finally:
            conn.close()


# ---------------------------
# Main Obligations Tab Container
# ---------------------------
class ObligationsTab(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Apply one global style
        self.setStyleSheet("""
            QWidget {
                background: #f4f6f9;
            }
            QLabel {
                font-size: 14px;
                font-weight: bold;
                color: #002244;
            }
            QPushButton {
                background-color: #002244;
                color: white;
                border-radius: 5px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #990000;
            }
            QTableWidget {
                background: white;
                alternate-background-color: #eef5ff;
                gridline-color: #cccccc;
            }
        """)

        # Add both tabs
        self.addTab(ObligationsMasterTab(), "📌 Master Obligations")
        self.addTab(ChurchPaymentsTab(), "🏛️ Church Payments")

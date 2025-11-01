from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QMessageBox, QInputDialog
)
from PyQt5.QtCore import Qt
import pymysql
from datetime import datetime
from db.connection import get_connection
from ui.savings_transactions_window import SavingsTransactionsWindow


class SavingsTab(QWidget):
    def __init__(self, parent=None, role="Viewer"):
        super().__init__(parent)
        self.parent_window = parent
        self.role = role  # 🔹 store user role for access control

        layout = QVBoxLayout()
        self.setLayout(layout)

        # --- Table of member savings ---
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Church", "Savings"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.cellDoubleClicked.connect(self.open_transactions)
        layout.addWidget(self.table)

        # --- Buttons ---
        self.btn_refresh = QPushButton("🔄 Refresh Savings")
        self.btn_refresh.clicked.connect(self.load_savings)
        layout.addWidget(self.btn_refresh)

        self.btn_adjust = QPushButton("✏️ Manual Adjustment")
        self.btn_adjust.clicked.connect(self.add_deposit)
        layout.addWidget(self.btn_adjust)

        self.btn_view = QPushButton("📜 View Transactions")
        self.btn_view.clicked.connect(self.open_selected_transactions)
        layout.addWidget(self.btn_view)

        # 🔒 Role restriction
        if self.role == "Viewer":
            self.btn_adjust.setEnabled(False)  # Viewers cannot modify balances

        self.load_savings()

    # ------------------- Load Data -------------------
    def load_savings(self):
        """Load SACCO members and their savings balances"""
        self.table.setRowCount(0)
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Could not connect to database")
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT p.id, p.name, c.name AS church_name,
                        COALESCE(SUM(st.amount), 0) AS savings
                    FROM sacco_members sm
                    JOIN pastors p ON sm.pastor_id = p.id
                    JOIN churches c ON p.church_id = c.id
                    LEFT JOIN sacco_savings_transactions st ON st.pastor_id = p.id
                    GROUP BY p.id, p.name, c.name
                    ORDER BY p.id ASC
                """)
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))

                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(row["church_name"]))
                    self.table.setItem(i, 3, QTableWidgetItem(str(row["savings"])))
        except Exception as e:
            QMessageBox.critical(self, "Database Error", str(e))
        finally:
            conn.close()

    # ------------------- Manual Adjustment -------------------
    def add_deposit(self):
        """Manual adjustment – only Admin or Finance can perform"""
        if self.role not in ["Admin", "Finance"]:
            QMessageBox.warning(self, "Access Denied", "You do not have permission to modify savings.")
            return

        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "No Selection", "Please select a member first.")
            return

        pastor_id = int(self.table.item(selected, 0).text())
        name = self.table.item(selected, 1).text()

        amount, ok = QInputDialog.getDouble(
            self, "Manual Adjustment", f"Enter adjustment amount for {name}:",
            decimals=2
        )
        if not ok or amount == 0:
            return

        now = datetime.now()
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO sacco_savings_transactions 
                        (pastor_id, amount, month, year, description, transacted_at)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                """, (pastor_id, amount, now.month, now.year, "Manual adjustment"))
                conn.commit()

            QMessageBox.information(self, "Success", f"Adjustment of {amount} applied for {name}")
            self.load_savings()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to update savings: {e}")
        finally:
            conn.close()

    # ------------------- Transaction View -------------------
    def open_transactions(self, row, col):
        pastor_id = int(self.table.item(row, 0).text())
        name = self.table.item(row, 1).text()
        self.show_transactions(pastor_id, name)

    def open_selected_transactions(self):
        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "No Selection", "Please select a member first.")
            return
        pastor_id = int(self.table.item(selected, 0).text())
        name = self.table.item(selected, 1).text()
        self.show_transactions(pastor_id, name)

    def show_transactions(self, pastor_id, name):
        """Open transaction history window"""
        self.tx_window = SavingsTransactionsWindow(pastor_id, name)
        self.tx_window.show()

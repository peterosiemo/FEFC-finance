# savings_transactions_window.py
from PyQt5.QtWidgets import QMainWindow, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
import pymysql
from db.connection import get_connection


class SavingsTransactionsWindow(QMainWindow):
    def __init__(self, pastor_id, pastor_name):
        super().__init__()
        self.pastor_id = pastor_id
        self.pastor_name = pastor_name
        self.setWindowTitle(f"Savings Transactions - {pastor_name}")
        self.resize(600, 400)

        central = QWidget()
        layout = QVBoxLayout(central)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Amount", "Month", "Year", "Description"])
        layout.addWidget(self.table)

        self.setCentralWidget(central)
        self.load_transactions()

    def load_transactions(self):
        conn = get_connection()
        if not conn:
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT id, amount, month, year, description
                    FROM sacco_savings_transactions
                    WHERE pastor_id = %s
                    ORDER BY year DESC, month DESC, id DESC
                """, (self.pastor_id,))
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))

                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(str(row["amount"])))
                    self.table.setItem(i, 2, QTableWidgetItem(str(row["month"])))
                    self.table.setItem(i, 3, QTableWidgetItem(str(row["year"])))
                    self.table.setItem(i, 4, QTableWidgetItem(row["description"] or ""))
        finally:
            conn.close()


#sacco_loans_tab.py
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QMessageBox, QInputDialog, QComboBox, QLabel
from db.connection import get_connection
import pymysql

class LoansTab(QWidget):
    def __init__(self):
        super().__init__()

        layout = QVBoxLayout()

        # Table
        self.table = QTableWidget()
        layout.addWidget(self.table)

        # Pastor dropdown
        self.pastor_dropdown = QComboBox()
        self.pastor_dropdown.setEditable(True)  # searchable
        layout.addWidget(QLabel("Select Pastor:"))
        layout.addWidget(self.pastor_dropdown)
        self.load_pastors()

        # Buttons
        btn_refresh = QPushButton("Refresh Loans")
        btn_refresh.clicked.connect(self.load_loans)
        layout.addWidget(btn_refresh)

        btn_issue = QPushButton("Issue Loan")
        btn_issue.clicked.connect(self.issue_loan_action)
        layout.addWidget(btn_issue)

        # ⚠️ We leave out repay button for now (since handled by deductions engine)
        # Future: Add repayment history inside Profile tab

        self.setLayout(layout)
        self.load_loans()

    def load_loans(self):
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT l.id, p.name AS pastor_name, l.amount,
                           l.balance, l.status, l.issued_at
                    FROM loans l
                    JOIN pastors p ON l.pastor_id = p.id
                """)
                rows = cursor.fetchall()

                self.table.setRowCount(len(rows))
                self.table.setColumnCount(6)
                self.table.setHorizontalHeaderLabels(
                    ["Loan ID", "Pastor", "Amount", "Balance", "Status", "Issued At"]
                )

                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["pastor_name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(str(row["amount"])))
                    self.table.setItem(i, 3, QTableWidgetItem(str(row["balance"])))
                    self.table.setItem(i, 4, QTableWidgetItem(row["status"]))
                    self.table.setItem(i, 5, QTableWidgetItem(str(row["issued_at"])))
        finally:
            conn.close()

    def issue_loan_action(self):
        pastor_id = self.pastor_dropdown.currentData()
        if not pastor_id:
            QMessageBox.warning(self, "Error", "Please select a pastor.")
            return

        amount, ok1 = QInputDialog.getDouble(self, "Issue Loan", "Loan Amount:")
        if not ok1:
            return
        installment, ok2 = QInputDialog.getDouble(self, "Issue Loan", "Monthly Installment:")
        if not ok2:
            return
        interest_rate, ok3 = QInputDialog.getDouble(self, "Issue Loan", "Interest Rate (%):", 5, 0, 100, 1)
        if not ok3:
            return
        term_months, ok4 = QInputDialog.getInt(self, "Issue Loan", "Term (months):", 12, 1, 120)
        if not ok4:
            return

        from deductions.engine import issue_loan
        if issue_loan(pastor_id, amount, installment, interest_rate, term_months):
            QMessageBox.information(self, "Success", "Loan issued successfully.")
            self.load_loans()
        else:
            QMessageBox.critical(self, "Error", "Failed to issue loan.")

    def load_pastors(self):
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("SELECT id, name FROM pastors ORDER BY name")
                pastors = cursor.fetchall()
                for p in pastors:
                    self.pastor_dropdown.addItem(p["name"], p["id"])
        finally:
            conn.close()

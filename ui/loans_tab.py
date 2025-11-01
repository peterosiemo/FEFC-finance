from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QMessageBox, QProgressBar, QDialog,
    QFormLayout, QDoubleSpinBox, QSpinBox, QDialogButtonBox, QComboBox, QLabel, QHBoxLayout
)
from PyQt5.QtCore import Qt
import pymysql
from db.connection import get_connection
from deductions.engine import issue_loan
from .loan_repayments_window import LoanRepaymentsWindow


class LoansTab(QWidget):
    
    def __init__(self, parent=None, role="Viewer"):
        super().__init__(parent)
        self.role = role  # 👈 store user role for access control
        self.setObjectName("LoansTab")
        self.setStyleSheet("""
            QWidget#LoansTab {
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

        layout = QVBoxLayout()

        # --- Header
        self.title = QLabel("💳 Loans Management")
        layout.addWidget(self.title)

        # --- Summary label
        self.summary_label = QLabel("Summary: No loans loaded")
        self.summary_label.setAlignment(Qt.AlignCenter)
        self.summary_label.setStyleSheet("font-weight: bold; font-size: 14px; margin: 5px;")
        layout.addWidget(self.summary_label)

        # --- Loans Table
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(self.open_repayment_history)
        layout.addWidget(self.table)

        # --- Pastor dropdown (for issuing loans only)
        dropdown_layout = QHBoxLayout()
        dropdown_layout.addWidget(QLabel("Select Pastor (SACCO member):"))
        self.pastor_dropdown = QComboBox()
        self.pastor_dropdown.setEditable(True)  # searchable
        dropdown_layout.addWidget(self.pastor_dropdown)
        layout.addLayout(dropdown_layout)
        self.load_pastors()

        # --- Buttons
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("🔄 Refresh Loans")
        btn_refresh.clicked.connect(self.load_loans)
        btn_issue = QPushButton("➕ Issue Loan")
        btn_issue.clicked.connect(self.issue_loan_action)
        btn_history = QPushButton("📜 View Repayment History")
        btn_history.clicked.connect(self.open_repayment_history)

        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(btn_issue)
        btn_layout.addWidget(btn_history)
        layout.addLayout(btn_layout)

        self.setLayout(layout)

        # 🔒 Restrict viewer access
        if self.role == "Viewer":
            btn_issue.setEnabled(False)

        self.load_loans()

    # -----------------------------
    # Load pastors (only SACCO members)
    # -----------------------------
    def load_pastors(self):
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("SELECT id, name FROM pastors WHERE is_sacco_member=1 ORDER BY name")
                pastors = cursor.fetchall()
                self.pastor_dropdown.clear()
                for p in pastors:
                    self.pastor_dropdown.addItem(p["name"], p["id"])
        finally:
            conn.close()

    # -----------------------------
    # Load loans
    # -----------------------------
    def load_loans(self):
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT l.id, p.name AS pastor_name,
                           l.amount, l.balance, l.principal, l.status, l.issued_at
                    FROM loans l
                    JOIN pastors p ON l.pastor_id = p.id
                    ORDER BY l.id DESC
                """)
                rows = cursor.fetchall()

                self.table.setRowCount(len(rows))
                self.table.setColumnCount(7)
                self.table.setHorizontalHeaderLabels([
                    "Loan ID", "Pastor", "Amount", "Balance",
                    "Progress", "Status", "Issued At"
                ])

                total_balance = 0
                active_loans = 0

                for i, row in enumerate(rows):
                    loan_id = row["id"]
                    amount = float(row["amount"])
                    balance = float(row["balance"])
                    principal = float(row.get("principal", 0))

                    # Repayment progress
                    paid_so_far = principal - balance if principal > 0 else 0
                    progress = round((paid_so_far / principal) * 100, 2) if principal > 0 else 0

                    # Loan status
                    status = "Cleared" if balance <= 0 else row.get("status", "Active")

                    # Accumulate totals
                    if status == "Active":
                        total_balance += balance
                        active_loans += 1

                    # Fill table
                    self.table.setItem(i, 0, QTableWidgetItem(str(loan_id)))
                    self.table.setItem(i, 1, QTableWidgetItem(row["pastor_name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(f"{amount:,.2f}"))
                    self.table.setItem(i, 3, QTableWidgetItem(f"{balance:,.2f}"))

                    # Progress bar
                    progress_bar = QProgressBar()
                    progress_bar.setValue(int(progress))
                    if progress < 25:
                        progress_bar.setStyleSheet("QProgressBar::chunk { background-color: red; }")
                    elif progress < 75:
                        progress_bar.setStyleSheet("QProgressBar::chunk { background-color: orange; }")
                    else:
                        progress_bar.setStyleSheet("QProgressBar::chunk { background-color: green; }")
                    progress_bar.setFormat(f"{progress}%")
                    progress_bar.setAlignment(Qt.AlignCenter)
                    self.table.setCellWidget(i, 4, progress_bar)

                    self.table.setItem(i, 5, QTableWidgetItem(status))
                    self.table.setItem(i, 6, QTableWidgetItem(str(row["issued_at"])))

                # --- Update summary label
                self.summary_label.setText(
                    f"Active Loans: {active_loans} | Total Outstanding Balance: {total_balance:,.2f}"
                )

        finally:
            conn.close()

    # -----------------------------
    # Issue loan
    # -----------------------------
    def issue_loan_action(self):
        if self.role not in ["Admin", "Finance"]:
            QMessageBox.warning(self, "Access Denied", "Only Admin or Finance can issue loans.")
            return

        pastor_id = self.pastor_dropdown.currentData()
        if not pastor_id:
            QMessageBox.warning(self, "Error", "Please select a SACCO member.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("➕ Issue Loan")
        form = QFormLayout(dialog)

        spin_amount = QDoubleSpinBox()
        spin_amount.setMaximum(1_000_000)
        spin_amount.setDecimals(2)
        form.addRow("Amount:", spin_amount)

        spin_interest = QDoubleSpinBox()
        spin_interest.setSuffix(" %")
        spin_interest.setDecimals(2)
        spin_interest.setValue(10.0)
        spin_interest.setRange(0, 100)
        form.addRow("Interest Rate:", spin_interest)

        spin_term = QSpinBox()
        spin_term.setRange(1, 120)
        spin_term.setValue(12)
        form.addRow("Term (months):", spin_term)

        spin_installment = QDoubleSpinBox()
        spin_installment.setMaximum(1_000_000)
        spin_installment.setDecimals(2)
        form.addRow("Installment (auto-calc if 0):", spin_installment)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        form.addRow(buttons)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)

        if dialog.exec_() == QDialog.Accepted:
            amount = spin_amount.value()
            interest_rate = spin_interest.value()
            term_months = spin_term.value()
            installment = spin_installment.value()

            if installment <= 0:
                monthly_rate = (interest_rate / 100) / 12
                if monthly_rate > 0:
                    installment = (amount * monthly_rate) / (1 - (1 + monthly_rate) ** -term_months)
                else:
                    installment = amount / term_months

            success = issue_loan(pastor_id, amount, installment, interest_rate, term_months)
            if success:
                QMessageBox.information(self, "Success", "Loan issued successfully.")
                self.load_loans()
            else:
                QMessageBox.critical(self, "Error", "Failed to issue loan.")

    # -----------------------------
    # Repayment history
    # -----------------------------
    def open_repayment_history(self, row=None, col=None):
        """Open repayment history for selected loan."""
        if row is None:  # button clicked
            selected = self.table.currentRow()
        else:  # double-clicked
            selected = row

        if selected < 0:
            QMessageBox.warning(self, "No Selection", "Please select a loan first.")
            return

        loan_id = int(self.table.item(selected, 0).text())
        self.rpwin = LoanRepaymentsWindow(loan_id=loan_id, current_user_role=self.role)
        self.rpwin.show()

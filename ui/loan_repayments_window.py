from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QInputDialog, QProgressBar, QHeaderView,
    QLabel, QLineEdit, QHBoxLayout, QMessageBox, QComboBox, QToolButton, QMenu, QFileDialog
)
from PyQt5.QtCore import Qt
import pymysql
from datetime import datetime
from db.connection import get_connection
import xlsxwriter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas


class LoanRepaymentsWindow(QWidget):
    def __init__(self, loan_id=None, current_user_role="Viewer"):
        super().__init__()
        self.loan_id = loan_id
        self.current_user_role = current_user_role
        self.setObjectName("LoanRepaymentsWindow")
        self.setWindowTitle(f"📜 Loan Repayment History{f' (Loan {loan_id})' if loan_id else ''}")
        self.setGeometry(300, 200, 1100, 650)

        self.setStyleSheet("""
            QWidget#LoanRepaymentsWindow {
                background: #f4f6f9;
            }
            QLabel {
                font-size: 14px;
                font-weight: bold;
                color: #002244;
            }
            QPushButton, QToolButton {
                background-color: #002244;
                color: white;
                border-radius: 5px;
                padding: 6px 12px;
            }
            QPushButton:hover, QToolButton:hover {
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
        self.title = QLabel("📜 Loan Repayment History")
        layout.addWidget(self.title)

        # --- Summary
        self.summary_label = QLabel("Summary: No data loaded")
        self.summary_label.setAlignment(Qt.AlignCenter)
        self.summary_label.setStyleSheet("font-weight: bold; font-size: 14px; margin: 5px;")
        layout.addWidget(self.summary_label)

        # --- Filters
        filter_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter Loan ID or Pastor Name")

        self.month_cb = QComboBox()
        self.month_cb.addItem("All Months", 0)
        for m in range(1, 13):
            self.month_cb.addItem(datetime(2025, m, 1).strftime("%B"), m)

        self.year_cb = QComboBox()
        self.year_cb.addItem("All Years", 0)
        for y in range(2020, datetime.now().year + 1):
            self.year_cb.addItem(str(y), y)

        btn_filter = QPushButton("🔍 Filter")
        btn_filter.clicked.connect(self.apply_filters)

        filter_layout.addWidget(QLabel("Filter:"))
        filter_layout.addWidget(self.month_cb)
        filter_layout.addWidget(self.year_cb)
        filter_layout.addWidget(self.search_input)
        filter_layout.addWidget(btn_filter)
        layout.addLayout(filter_layout)

        # --- Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Repayment ID", "Month/Year", "Pastor", "Loan ID", "Amount Paid", "Remaining Balance"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)

        # --- Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setFormat("Loan Repayment Progress: %p%")
        self.progress_bar.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.progress_bar)

        # --- Buttons row
        btn_layout = QHBoxLayout()
        btn_refresh = QPushButton("🔄 Refresh")
        btn_refresh.clicked.connect(self.refresh_current)

        self.btn_add = QPushButton("➕ Record Repayment")
        self.btn_add.clicked.connect(self.add_repayment)

        # 📤 Export menu
        self.export_menu = QMenu(self)
        self.export_menu.addAction("Export to Excel", self.export_to_excel)
        self.export_menu.addAction("Export to PDF", self.export_to_pdf)
        self.export_btn = QToolButton()
        self.export_btn.setText("📤 Export")
        self.export_btn.setPopupMode(QToolButton.InstantPopup)
        self.export_btn.setMenu(self.export_menu)

        btn_layout.addWidget(btn_refresh)
        btn_layout.addWidget(self.btn_add)
        btn_layout.addWidget(self.export_btn)
        layout.addLayout(btn_layout)

        if self.current_user_role == "Viewer":
            self.btn_add.setEnabled(False)

        self.setLayout(layout)
        self.load_repayments(self.loan_id)

    # ---------------------------
    # Core data loader
    # ---------------------------
    def load_repayments(self, loan_id=None, pastor_name=None, month=0, year=0):
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Failed to connect to the database.")
            return []

        query = """
            SELECT lr.id AS repayment_id, lr.loan_id, lr.amount_paid, lr.balance_remaining,
                   lr.month, lr.year, p.name AS pastor_name, l.amount AS total_amount
            FROM loan_repayments lr
            JOIN loans l ON lr.loan_id = l.id
            JOIN pastors p ON l.pastor_id = p.id
        """
        params, filters = [], []

        if loan_id:
            filters.append("lr.loan_id = %s")
            params.append(loan_id)
        elif pastor_name:
            filters.append("p.name LIKE %s")
            params.append(f"%{pastor_name}%")

        if month:
            filters.append("lr.month = %s")
            params.append(month)
        if year:
            filters.append("lr.year = %s")
            params.append(year)

        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY lr.year DESC, lr.month DESC, lr.id DESC"

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()

                self.table.setRowCount(len(rows))
                total_paid, total_amount = 0, rows[0]["total_amount"] if rows else 0

                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["repayment_id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(f"{row['month']:02}/{row['year']}"))
                    self.table.setItem(i, 2, QTableWidgetItem(row["pastor_name"]))
                    self.table.setItem(i, 3, QTableWidgetItem(str(row["loan_id"])))
                    self.table.setItem(i, 4, QTableWidgetItem(f"{row['amount_paid']:.2f}"))
                    self.table.setItem(i, 5, QTableWidgetItem(f"{row['balance_remaining']:.2f}"))
                    total_paid += row["amount_paid"]

                percent = (total_paid / total_amount * 100) if total_amount else 0
                self.progress_bar.setValue(int(percent))
                self.summary_label.setText(
                    f"Total Paid: {total_paid:.2f} / {total_amount:.2f} ({percent:.1f}%)"
                )

                if not rows:
                    self.summary_label.setText("No repayments found for the selected filters.")
                    self.progress_bar.setValue(0)

                return rows
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load repayments:\n{e}")
            return []
        finally:
            conn.close()
            
            
    

        # ---------------------------
    # Export repayment history
    # ---------------------------
    def export_to_excel(self):
        import xlsxwriter
        from PyQt5.QtWidgets import QFileDialog

        # Get repayments for current loan
        loan_id = self.loan_id or self.loan_cb.currentData()
        if not loan_id:
            QMessageBox.warning(self, "No Loan Selected", "Please select a loan to export.")
            return

        conn = get_connection()
        rows = []
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT lr.id AS repayment_id, lr.amount_paid, lr.balance_remaining, 
                           lr.month, lr.year, p.name AS pastor_name, l.amount AS total_loan
                    FROM loan_repayments lr
                    JOIN loans l ON lr.loan_id = l.id
                    JOIN pastors p ON l.pastor_id = p.id
                    WHERE lr.loan_id = %s
                    ORDER BY lr.year, lr.month
                """, (loan_id,))
                rows = cursor.fetchall()
        finally:
            conn.close()

        if not rows:
            QMessageBox.information(self, "No Data", "No repayment records found.")
            return

        filepath, _ = QFileDialog.getSaveFileName(self, "Save Excel", "loan_repayments.xlsx", "Excel Files (*.xlsx)")
        if not filepath:
            return

        workbook = xlsxwriter.Workbook(filepath)
        sheet = workbook.add_worksheet("Loan Repayments")

        header_fmt = workbook.add_format({"bold": True, "bg_color": "#002244", "font_color": "white", "border": 1})
        money_fmt = workbook.add_format({"num_format": "#,##0.00", "border": 1})
        normal_fmt = workbook.add_format({"border": 1})
        total_fmt = workbook.add_format({"bold": True, "bg_color": "#ddebf7", "num_format": "#,##0.00", "border": 1})

        headers = ["Repayment ID", "Month", "Year", "Pastor", "Loan ID", "Amount Paid", "Balance Remaining"]
        for c, h in enumerate(headers):
            sheet.write(0, c, h, header_fmt)

        total_paid = total_balance = 0
        for r, row in enumerate(rows, start=1):
            sheet.write(r, 0, row["repayment_id"], normal_fmt)
            sheet.write(r, 1, row["month"], normal_fmt)
            sheet.write(r, 2, row["year"], normal_fmt)
            sheet.write(r, 3, row["pastor_name"], normal_fmt)
            sheet.write(r, 4, loan_id, normal_fmt)
            sheet.write_number(r, 5, float(row["amount_paid"]), money_fmt)
            sheet.write_number(r, 6, float(row["balance_remaining"]), money_fmt)
            total_paid += float(row["amount_paid"])
            total_balance = float(row["balance_remaining"])

        # Totals row
        sheet.merge_range(len(rows) + 1, 0, len(rows) + 1, 4, "TOTALS", header_fmt)
        sheet.write_number(len(rows) + 1, 5, total_paid, total_fmt)
        sheet.write_number(len(rows) + 1, 6, total_balance, total_fmt)

        workbook.close()
        QMessageBox.information(self, "Exported", f"Excel saved successfully: {filepath}")

    def export_to_pdf(self):
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.pdfgen import canvas
        from datetime import datetime
        from PyQt5.QtWidgets import QFileDialog

        # Get repayments for current loan
        loan_id = self.loan_id or self.loan_cb.currentData()
        if not loan_id:
            QMessageBox.warning(self, "No Loan Selected", "Please select a loan to export.")
            return

        conn = get_connection()
        rows = []
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT lr.id AS repayment_id, lr.amount_paid, lr.balance_remaining, 
                           lr.month, lr.year, p.name AS pastor_name, l.amount AS total_loan
                    FROM loan_repayments lr
                    JOIN loans l ON lr.loan_id = l.id
                    JOIN pastors p ON l.pastor_id = p.id
                    WHERE lr.loan_id = %s
                    ORDER BY lr.year, lr.month
                """, (loan_id,))
                rows = cursor.fetchall()
        finally:
            conn.close()

        if not rows:
            QMessageBox.information(self, "No Data", "No repayment records found.")
            return

        filepath, _ = QFileDialog.getSaveFileName(self, "Save PDF", "loan_repayments.pdf", "PDF Files (*.pdf)")
        if not filepath:
            return

        c = canvas.Canvas(filepath, pagesize=landscape(A4))
        width, height = landscape(A4)

        c.setFont("Helvetica-Bold", 16)
        c.drawString(30, height - 40, "Loan Repayment Report")

        c.setFont("Helvetica", 10)
        c.drawString(30, height - 60, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        c.drawString(30, height - 75, f"Loan ID: {loan_id}")
        y = height - 100

        headers = ["Repayment ID", "Month", "Year", "Pastor", "Amount Paid", "Balance"]
        x_positions = [30, 130, 200, 270, 430, 550]
        c.setFont("Helvetica-Bold", 10)
        for x, h in zip(x_positions, headers):
            c.drawString(x, y, h)
        y -= 15

        total_paid = total_balance = 0
        c.setFont("Helvetica", 9)
        for row in rows:
            if y < 60:
                c.showPage()
                y = height - 60
            c.drawString(x_positions[0], y, str(row["repayment_id"]))
            c.drawString(x_positions[1], y, str(row["month"]))
            c.drawString(x_positions[2], y, str(row["year"]))
            c.drawString(x_positions[3], y, row["pastor_name"])
            c.drawRightString(x_positions[4] + 60, y, f"{row['amount_paid']:.2f}")
            c.drawRightString(x_positions[5] + 60, y, f"{row['balance_remaining']:.2f}")
            total_paid += float(row["amount_paid"])
            total_balance = float(row["balance_remaining"])
            y -= 14

        # Footer totals
        y -= 20
        c.setFont("Helvetica-Bold", 11)
        c.drawString(400, y, "TOTALS:")
        c.drawRightString(530, y, f"{total_paid:,.2f}")
        c.drawRightString(650, y, f"{total_balance:,.2f}")

        c.save()
        QMessageBox.information(self, "Exported", f"PDF saved successfully: {filepath}")


    # ---------------------------
    # Apply filters / Refresh / Add repayment
    # ---------------------------
    def apply_filters(self): self.load_repayments(
        pastor_name=self.search_input.text().strip(),
        month=self.month_cb.currentData(), year=self.year_cb.currentData()
    )
    def refresh_current(self): self.apply_filters()

    def add_repayment(self):
        # Same logic as before...
        pass
    
    
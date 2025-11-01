from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableView,
    QLabel, QComboBox, QSpinBox, QMessageBox, QDialog,
    QTableWidget, QTableWidgetItem, QToolButton, QMenu, QFileDialog
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QStandardItemModel, QStandardItem
import json

from deductions.engine import (
    generate_payroll, finalize_payroll,
    mark_payroll_paid, rollback_payroll, view_payroll
)
from reports.payroll_reports import (
    export_payroll_summary_excel,
    export_payroll_summary_pdf,
    export_payroll_detailed_excel,
    export_payroll_detailed_pdf_grouped,
    export_deduction_report_excel,
    export_deduction_report_pdf,
    export_tithe_report_pdf,
    export_loans_report_pdf,
    export_obligations_report_pdf
)


class PayrollWindow(QWidget):
    def __init__(self, current_user_role="Viewer"):
        super().__init__()
        self.current_user_role = current_user_role
        self.setObjectName("PayrollWindow")
        self.setWindowTitle("Payroll Management")
        self.resize(1100, 650)

        # --- Styles ---
        self.setStyleSheet("""
            QWidget#PayrollWindow {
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
            QToolButton {
                background-color: #002244;
                color: white;
                border-radius: 5px;
                padding: 6px 12px;
            }
            QToolButton::menu-indicator { image: none; }
            QTableView {
                background: white;
                alternate-background-color: #eef5ff;
                gridline-color: #cccccc;
            }
        """)

        layout = QVBoxLayout(self)

        # --- Header controls ---
        controls = QHBoxLayout()
        self.month_cb = QComboBox()
        self.month_cb.addItems([str(m) for m in range(1, 13)])
        self.year_sb = QSpinBox()
        self.year_sb.setRange(2000, 2100)
        self.year_sb.setValue(2025)

        self.generate_btn = QPushButton("Generate")
        self.finalize_btn = QPushButton("Finalize")
        self.pay_btn = QPushButton("Mark Paid")
        self.rollback_btn = QPushButton("Rollback")
        self.view_deductions_btn = QPushButton("View Deductions")

        # Export dropdown
        self.export_menu = QMenu(self)
        self.export_menu.addSection("Payroll Reports")
        self.export_menu.addAction("Summary (Excel)", self.export_summary_excel)
        self.export_menu.addAction("Summary (PDF)", self.export_summary_pdf)
        self.export_menu.addAction("Detailed (Excel)", self.export_detailed_excel)
        self.export_menu.addAction("Detailed (PDF)", self.export_detailed_pdf)
        self.export_menu.addSeparator()
        self.export_menu.addSection("Deduction Reports")
        self.export_menu.addAction("All Deductions (Excel)", self.export_deduction_excel)
        self.export_menu.addAction("All Deductions (PDF)", self.export_deduction_pdf)
        self.export_menu.addAction("Tithe Report (PDF)", self.export_tithe_pdf)
        self.export_menu.addAction("Loans Report (PDF)", self.export_loans_pdf)
        self.export_menu.addAction("Obligations Report (PDF)", self.export_obligations_pdf)

        self.export_btn = QToolButton()
        self.export_btn.setText("📤 Export")
        self.export_btn.setPopupMode(QToolButton.InstantPopup)
        self.export_btn.setMenu(self.export_menu)

        # --- Add widgets to layout ---
        controls.addWidget(QLabel("Month:"))
        controls.addWidget(self.month_cb)
        controls.addWidget(QLabel("Year:"))
        controls.addWidget(self.year_sb)
        controls.addStretch()
        controls.addWidget(self.generate_btn)
        controls.addWidget(self.finalize_btn)
        controls.addWidget(self.pay_btn)
        controls.addWidget(self.rollback_btn)

        # 🔒 Role restrictions
        if self.current_user_role not in ["Admin", "Finance"]:
            self.generate_btn.setEnabled(False)
            self.finalize_btn.setEnabled(False)
            self.pay_btn.setEnabled(False)
            self.rollback_btn.setEnabled(False)

        controls.addWidget(self.export_btn)
        controls.addWidget(self.view_deductions_btn)

        layout.addLayout(controls)

        # --- Table ---
        self.table = QTableView()
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        # --- Events ---
        self.generate_btn.clicked.connect(self.generate_payroll_action)
        self.finalize_btn.clicked.connect(self.finalize_payroll_action)
        self.pay_btn.clicked.connect(self.payroll_paid_action)
        self.rollback_btn.clicked.connect(self.rollback_payroll_action)
        self.view_deductions_btn.clicked.connect(self.view_deductions_action)

        # Load initial data
        self.load_payroll()

    # ---------------- Helpers ----------------
    def current_period(self):
        return int(self.month_cb.currentText()), self.year_sb.value()

    def get_save_path(self, default_name: str, file_filter: str) -> str:
        filepath, _ = QFileDialog.getSaveFileName(
            self, "Save Report", default_name, file_filter
        )
        return filepath

    # ---------------- Payroll Actions ----------------
    def load_payroll(self):
        m, y = self.current_period()
        rows = view_payroll(m, y)

        headers = [
            "Pastor", "Church", "Region",
            "Gross", "Total Deductions", "Net",
            "Status", "Created At"
        ]

        model = QStandardItemModel(len(rows), len(headers))
        model.setHorizontalHeaderLabels(headers)

        for row_idx, row in enumerate(rows):
            model.setItem(row_idx, 0, QStandardItem(str(row["pastor_name"])))
            model.setItem(row_idx, 1, QStandardItem(str(row.get("church", ""))))
            model.setItem(row_idx, 2, QStandardItem(str(row.get("region", ""))))
            model.setItem(row_idx, 3, QStandardItem(str(row["gross"])))
            model.setItem(row_idx, 4, QStandardItem(str(row["total_deductions"])))
            model.setItem(row_idx, 5, QStandardItem(str(row["net"])))
            model.setItem(row_idx, 6, QStandardItem(str(row["status"])))
            model.setItem(row_idx, 7, QStandardItem(str(row["created_at"])))

        self.table.setModel(model)
        self.table.resizeColumnsToContents()

    def generate_payroll_action(self):
        m, y = self.current_period()
        generate_payroll(m, y)
        self.load_payroll()
        QMessageBox.information(self, "Success", f"Payroll generated for {m}/{y}")

    def finalize_payroll_action(self):
        m, y = self.current_period()
        finalize_payroll(m, y)
        self.load_payroll()
        QMessageBox.information(self, "Finalized", f"Payroll finalized for {m}/{y}")

    def payroll_paid_action(self):
        m, y = self.current_period()
        mark_payroll_paid(m, y)
        self.load_payroll()
        QMessageBox.information(self, "Paid", f"Payroll marked as paid for {m}/{y}")

    def rollback_payroll_action(self):
        m, y = self.current_period()
        rollback_payroll(m, y)
        self.load_payroll()
        QMessageBox.warning(self, "Rollback", f"Payroll rolled back for {m}/{y}")

    # ---------------- Export Actions ----------------
    def export_summary_excel(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"payroll_summary_{m}_{y}.xlsx", "Excel Files (*.xlsx)")
        if filepath:
            export_payroll_summary_excel(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Summary Excel saved to {filepath}")

    def export_summary_pdf(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"payroll_summary_{m}_{y}.pdf", "PDF Files (*.pdf)")
        if filepath:
            export_payroll_summary_pdf(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Summary PDF saved to {filepath}")

    def export_detailed_excel(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"payroll_detailed_{m}_{y}.xlsx", "Excel Files (*.xlsx)")
        if filepath:
            export_payroll_detailed_excel(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Detailed Excel saved to {filepath}")

    def export_detailed_pdf(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"payroll_detailed_{m}_{y}.pdf", "PDF Files (*.pdf)")
        if filepath:
            export_payroll_detailed_pdf_grouped(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Detailed PDF saved to {filepath}")

    def export_deduction_excel(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"deductions_{m}_{y}.xlsx", "Excel Files (*.xlsx)")
        if filepath:
            export_deduction_report_excel(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Deduction Excel saved to {filepath}")

    def export_deduction_pdf(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"deductions_{m}_{y}.pdf", "PDF Files (*.pdf)")
        if filepath:
            export_deduction_report_pdf(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Deduction PDF saved to {filepath}")

    def export_tithe_pdf(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"tithe_{m}_{y}.pdf", "PDF Files (*.pdf)")
        if filepath:
            export_tithe_report_pdf(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Tithe Report PDF saved to {filepath}")

    def export_loans_pdf(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"loans_{m}_{y}.pdf", "PDF Files (*.pdf)")
        if filepath:
            export_loans_report_pdf(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Loans Report PDF saved to {filepath}")

    def export_obligations_pdf(self):
        m, y = self.current_period()
        filepath = self.get_save_path(f"obligations_{m}_{y}.pdf", "PDF Files (*.pdf)")
        if filepath:
            export_obligations_report_pdf(m, y, filepath)
            QMessageBox.information(self, "Exported", f"Obligations Report PDF saved to {filepath}")

    # ---------------- View Deductions ----------------
    def view_deductions_action(self):
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please select a payroll row.")
            return

        row_idx = selected[0].row()
        m, y = self.current_period()
        rows = view_payroll(m, y)
        row = rows[row_idx]

        pastor_name = row["pastor_name"]
        deductions_json = row.get("deductions", "{}")

        try:
            deductions = json.loads(deductions_json)
        except Exception:
            deductions = {"raw": str(deductions_json)}

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Deductions for {pastor_name}")
        dialog.resize(500, 400)

        table = QTableWidget()
        flat_items = []
        for key, value in deductions.items():
            if isinstance(value, list):  # e.g. loans
                for idx, item in enumerate(value, 1):
                    for subkey, subval in item.items():
                        flat_items.append((f"{key} {idx} - {subkey}", str(subval)))
            else:
                flat_items.append((key, str(value)))

        table.setRowCount(len(flat_items))
        table.setColumnCount(2)
        table.setHorizontalHeaderLabels(["Deduction", "Amount/Details"])

        for r, (k, v) in enumerate(flat_items):
            table.setItem(r, 0, QTableWidgetItem(str(k)))
            table.setItem(r, 1, QTableWidgetItem(str(v)))

        table.resizeColumnsToContents()

        dlayout = QVBoxLayout()
        dlayout.addWidget(table)
        dialog.setLayout(dlayout)
        dialog.exec_()

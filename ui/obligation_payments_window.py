# ui/obligation_payments_window.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton,
    QComboBox, QFormLayout, QMessageBox, QDateEdit, QDoubleSpinBox
)
from PyQt5.QtCore import QDate
import pymysql
from db.connection import get_connection


class ObligationPaymentsWindow(QWidget):
    def __init__(self, parent=None, edit_payment=None):
        super().__init__(parent)
        self.setWindowTitle("Church Obligation Payment")
        self.resize(400, 300)

        self.parent_tab = parent
        self.edit_payment = edit_payment  # if passed, we are editing

        layout = QVBoxLayout()
        form = QFormLayout()

        # Select Church
        self.church_combo = QComboBox()
        self.load_churches()
        form.addRow(QLabel("Church:"), self.church_combo)

        # Select Obligation
        self.obligation_combo = QComboBox()
        self.load_obligations()
        form.addRow(QLabel("Obligation:"), self.obligation_combo)

        # Year
        self.year_input = QDateEdit()
        self.year_input.setDisplayFormat("yyyy")
        self.year_input.setDate(QDate.currentDate())
        form.addRow(QLabel("Year:"), self.year_input)

        # Amount
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setDecimals(2)
        self.amount_input.setMaximum(9999999)
        form.addRow(QLabel("Amount:"), self.amount_input)

        layout.addLayout(form)

        # Save Button
        save_btn = QPushButton("💾 Save Payment")
        save_btn.clicked.connect(self.save_payment)
        layout.addWidget(save_btn)

        self.setLayout(layout)

        # Prefill if editing
        if self.edit_payment:
            self.prefill_edit()

    def prefill_edit(self):
        """Prefill fields if editing an existing payment"""
        pid = self.edit_payment["id"]
        church_id = self.edit_payment["church_id"]
        obligation_id = self.edit_payment["obligation_id"]

        # Select correct church
        idx = self.church_combo.findData(church_id)
        if idx >= 0:
            self.church_combo.setCurrentIndex(idx)

        # Select obligation
        idx = self.obligation_combo.findData(obligation_id)
        if idx >= 0:
            self.obligation_combo.setCurrentIndex(idx)

        # Year
        self.year_input.setDate(QDate(int(self.edit_payment["year"]), 1, 1))

        # Amount
        self.amount_input.setValue(float(self.edit_payment["amount_paid"]))

    def load_churches(self):
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("SELECT id, name FROM churches ORDER BY name")
                for row in cursor.fetchall():
                    self.church_combo.addItem(row["name"], row["id"])
        finally:
            conn.close()

    def load_obligations(self):
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("SELECT id, name, month, amount FROM obligations ORDER BY month")
                for row in cursor.fetchall():
                    display = f"{row['name']} (Month {row['month']}) - Max {row['amount']}"
                    self.obligation_combo.addItem(display, row["id"])
        finally:
            conn.close()

    def save_payment(self):
        church_id = self.church_combo.currentData()
        obligation_id = self.obligation_combo.currentData()
        year = int(self.year_input.date().toString("yyyy"))
        amount_paid = float(self.amount_input.value())

        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Error", "Database connection failed")
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                # Get max obligation amount
                cursor.execute("SELECT amount FROM obligations WHERE id=%s", (obligation_id,))
                obligation = cursor.fetchone()
                if not obligation:
                    QMessageBox.warning(self, "Error", "Obligation not found")
                    return
                max_amount = float(obligation["amount"])

                # Get total paid so far (excluding current payment if editing)
                if self.edit_payment:
                    cursor.execute("""
                        SELECT COALESCE(SUM(amount_paid), 0) AS total_paid
                        FROM church_payments
                        WHERE church_id=%s AND obligation_id=%s AND year=%s AND id<>%s
                    """, (church_id, obligation_id, year, self.edit_payment["id"]))
                else:
                    cursor.execute("""
                        SELECT COALESCE(SUM(amount_paid), 0) AS total_paid
                        FROM church_payments
                        WHERE church_id=%s AND obligation_id=%s AND year=%s
                    """, (church_id, obligation_id, year))
                total_paid = float(cursor.fetchone()["total_paid"])

                balance = max_amount - total_paid
                if amount_paid > balance:
                    QMessageBox.warning(self, "Invalid Payment",
                        f"Payment exceeds remaining balance.\n"
                        f"Max: {max_amount}, Paid so far: {total_paid}, Balance: {balance}")
                    return

                if self.edit_payment:
                    # Update existing
                    cursor.execute("""
                        UPDATE church_payments
                        SET amount_paid=%s, year=%s
                        WHERE id=%s
                    """, (amount_paid, year, self.edit_payment["id"]))
                else:
                    # Insert new
                    cursor.execute("""
                        INSERT INTO church_payments (church_id, obligation_id, amount_paid, year, created_at)
                        VALUES (%s, %s, %s, %s, NOW())
                    """, (church_id, obligation_id, amount_paid, year))

                conn.commit()

            QMessageBox.information(self, "Success", "Payment saved successfully ✅")

            if self.parent_tab and hasattr(self.parent_tab, "load_payments"):
                self.parent_tab.load_payments()

            self.close()

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save: {e}")
        finally:
            conn.close()

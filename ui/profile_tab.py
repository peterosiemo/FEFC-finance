from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QComboBox, QMessageBox, QProgressBar
)
from PyQt5.QtChart import QChart, QChartView, QPieSeries
from PyQt5.QtGui import QPainter
from PyQt5.QtCore import Qt
import pymysql
from db.connection import get_connection


class ProfileTab(QWidget):
    def __init__(self, parent_window=None, role="Viewer"):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.current_pastor_id = None
        self.role = role

        layout = QVBoxLayout()
        self.info_label = QLabel("Select a SACCO member to view profile")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet("font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(self.info_label)

        # Member dropdown
        self.member_cb = QComboBox()
        self.member_cb.currentIndexChanged.connect(self.member_selected)
        layout.addWidget(self.member_cb)

        # Buttons
        btn_load = QPushButton("Load Profile")
        btn_load.clicked.connect(self.load_selected_profile)
        layout.addWidget(btn_load)

        if self.parent_window:
            btn_back = QPushButton("← Back to Members")
            btn_back.clicked.connect(lambda: self.parent_window.set_default_tab("Members"))
            layout.addWidget(btn_back)

            self.btn_savings = QPushButton("💰 View Savings")
            self.btn_savings.clicked.connect(self.goto_savings)
            self.btn_savings.setEnabled(False)
            layout.addWidget(self.btn_savings)

            self.btn_loans = QPushButton("📄 View Loans")
            self.btn_loans.clicked.connect(self.goto_loans)
            self.btn_loans.setEnabled(False)
            layout.addWidget(self.btn_loans)

        # --- Progress bar for loan repayment ---
        self.loan_progress = QProgressBar()
        self.loan_progress.setAlignment(Qt.AlignCenter)
        self.loan_progress.setFormat("Loan Repayment: %p%")
        self.loan_progress.hide()
        layout.addWidget(self.loan_progress)

        # --- Chart area ---
        self.chart_view = QChartView()
        self.chart_view.setRenderHint(QPainter.Antialiasing)
        layout.addWidget(self.chart_view)

        self.setLayout(layout)
        self.load_member_dropdown()

    # ------------------------------
    # Load dropdown
    # ------------------------------
    def load_member_dropdown(self):
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Failed to connect to the database.")
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT p.id, p.name
                    FROM sacco_members sm
                    JOIN pastors p ON sm.pastor_id = p.id
                    ORDER BY p.name ASC
                """)
                rows = cursor.fetchall()
                self.member_cb.clear()
                for r in rows:
                    self.member_cb.addItem(r["name"], r["id"])
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load members:\n{e}")
        finally:
            conn.close()

    def member_selected(self, index):
        if index >= 0:
            self.current_pastor_id = self.member_cb.itemData(index)

    def load_selected_profile(self):
        if not self.current_pastor_id:
            QMessageBox.warning(self, "No Selection", "Please select a SACCO member first.")
            return
        self.load_profile(self.current_pastor_id)

    # ------------------------------
    # Load full profile data
    # ------------------------------
    def load_profile(self, pastor_id: int):
        self.current_pastor_id = pastor_id
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Database connection failed.")
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                # Pastor info
                cursor.execute("SELECT name, allowance FROM pastors WHERE id = %s", (pastor_id,))
                pastor = cursor.fetchone()
                if not pastor:
                    QMessageBox.warning(self, "Not Found", "Pastor not found.")
                    return

                # Total savings
                cursor.execute("""
                    SELECT COALESCE(SUM(amount), 0) AS savings
                    FROM sacco_savings_transactions
                    WHERE pastor_id = %s
                """, (pastor_id,))
                savings = float(cursor.fetchone()["savings"] or 0)

                # Loan info (use correct table + columns)
                cursor.execute("""
                    SELECT COUNT(*) AS total_loans,
                           COALESCE(SUM(total_repayable), 0) AS total_borrowed,
                           COALESCE(SUM(balance), 0) AS total_balance
                    FROM loans
                    WHERE pastor_id = %s
                """, (pastor_id,))
                loan = cursor.fetchone() or {}

                total_loans = loan.get("total_loans", 0) or 0
                total_borrowed = float(loan.get("total_borrowed", 0) or 0)
                total_balance = float(loan.get("total_balance", 0) or 0)

                # Repayment progress (color-coded)
                if total_borrowed > 0:
                    progress = int(((total_borrowed - total_balance) / total_borrowed) * 100)
                    self.loan_progress.setValue(progress)
                    self.loan_progress.show()

                    # 🎨 Dynamic color coding
                    if progress < 25:
                        color = "#d9534f"  # Red (danger)
                    elif progress < 75:
                        color = "#f0ad4e"  # Orange (warning)
                    else:
                        color = "#5cb85c"  # Green (success)

                    self.loan_progress.setStyleSheet(f"""
                        QProgressBar {{
                            border: 1px solid #ccc;
                            border-radius: 5px;
                            text-align: center;
                        }}
                        QProgressBar::chunk {{
                            background-color: {color};
                            width: 20px;
                        }}
                    """)
                else:
                    self.loan_progress.hide()

                # Info text
                loan_text = (
                    f"Total Loans: {total_loans}<br>"
                    f"Borrowed: {total_borrowed:,.2f}<br>"
                    f"Outstanding Balance: {total_balance:,.2f}"
                    if total_loans > 0 else "No active loans"
                )

                self.info_label.setText(
                    f"<b>Member Profile</b><br>"
                    f"<b>Pastor:</b> {pastor['name']} (ID {pastor_id})<br>"
                    f"<b>Allowance:</b> {pastor['allowance']:.2f}<br>"
                    f"<b>Savings:</b> {savings:,.2f}<br>"
                    f"{loan_text}"
                )

                # Enable buttons after loading
                if self.parent_window:
                    self.btn_savings.setEnabled(True)
                    self.btn_loans.setEnabled(True)

                # Update chart visualization
                self.update_chart(savings, total_balance)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load profile:\n{e}")
        finally:
            conn.close()

    # ------------------------------
    # Chart Visualization (green = savings, red = loans)
    # ------------------------------
    def update_chart(self, savings, loan_balance):
        series = QPieSeries()

        if savings > 0:
            s = series.append(f"Savings ({savings:,.2f})", savings)
            s.setBrush(Qt.green)
            s.setLabelBrush(Qt.black)
            s.setToolTip(f"Savings: {savings:,.2f} KES")

        if loan_balance > 0:
            l = series.append(f"Loan Balance ({loan_balance:,.2f})", loan_balance)
            l.setBrush(Qt.red)
            l.setLabelBrush(Qt.black)
            l.setToolTip(f"Outstanding Loan: {loan_balance:,.2f} KES")

        if savings == 0 and loan_balance == 0:
            n = series.append("No Financial Data", 1)
            n.setBrush(Qt.gray)
            n.setLabelBrush(Qt.white)
            n.setToolTip("No data available")

        series.setLabelsVisible(True)

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("💹 Savings vs Loan Balance")
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignBottom)

        self.chart_view.setChart(chart)

    # ------------------------------
    # Navigation
    # ------------------------------
    def goto_savings(self):
        if self.parent_window and self.current_pastor_id:
            self.parent_window.set_default_tab("Savings")

    def goto_loans(self):
        if self.parent_window and self.current_pastor_id:
            self.parent_window.set_default_tab("Loans")
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QComboBox, QMessageBox, QProgressBar
)
from PyQt5.QtChart import QChart, QChartView, QPieSeries
from PyQt5.QtGui import QPainter
from PyQt5.QtCore import Qt
import pymysql
from db.connection import get_connection


class ProfileTab(QWidget):
    def __init__(self, parent_window=None, role="Viewer"):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.current_pastor_id = None
        self.role = role

        layout = QVBoxLayout()
        self.info_label = QLabel("Select a SACCO member to view profile")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet("font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(self.info_label)

        # Member dropdown
        self.member_cb = QComboBox()
        self.member_cb.currentIndexChanged.connect(self.member_selected)
        layout.addWidget(self.member_cb)

        # Buttons
        btn_load = QPushButton("Load Profile")
        btn_load.clicked.connect(self.load_selected_profile)
        layout.addWidget(btn_load)

        if self.parent_window:
            btn_back = QPushButton("← Back to Members")
            btn_back.clicked.connect(lambda: self.parent_window.set_default_tab("Members"))
            layout.addWidget(btn_back)

            self.btn_savings = QPushButton("💰 View Savings")
            self.btn_savings.clicked.connect(self.goto_savings)
            self.btn_savings.setEnabled(False)
            layout.addWidget(self.btn_savings)

            self.btn_loans = QPushButton("📄 View Loans")
            self.btn_loans.clicked.connect(self.goto_loans)
            self.btn_loans.setEnabled(False)
            layout.addWidget(self.btn_loans)

        # --- Progress bar for loan repayment ---
        self.loan_progress = QProgressBar()
        self.loan_progress.setAlignment(Qt.AlignCenter)
        self.loan_progress.setFormat("Loan Repayment: %p%")
        self.loan_progress.hide()
        layout.addWidget(self.loan_progress)

        # --- Chart area ---
        self.chart_view = QChartView()
        self.chart_view.setRenderHint(QPainter.Antialiasing)
        layout.addWidget(self.chart_view)

        self.setLayout(layout)
        self.load_member_dropdown()

    # ------------------------------
    # Load dropdown
    # ------------------------------
    def load_member_dropdown(self):
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Failed to connect to the database.")
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT p.id, p.name
                    FROM sacco_members sm
                    JOIN pastors p ON sm.pastor_id = p.id
                    ORDER BY p.name ASC
                """)
                rows = cursor.fetchall()
                self.member_cb.clear()
                for r in rows:
                    self.member_cb.addItem(r["name"], r["id"])
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load members:\n{e}")
        finally:
            conn.close()

    def member_selected(self, index):
        if index >= 0:
            self.current_pastor_id = self.member_cb.itemData(index)

    def load_selected_profile(self):
        if not self.current_pastor_id:
            QMessageBox.warning(self, "No Selection", "Please select a SACCO member first.")
            return
        self.load_profile(self.current_pastor_id)

    # ------------------------------
    # Load full profile data
    # ------------------------------
    def load_profile(self, pastor_id: int):
        self.current_pastor_id = pastor_id
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Database connection failed.")
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                # Pastor info
                cursor.execute("SELECT name, allowance FROM pastors WHERE id = %s", (pastor_id,))
                pastor = cursor.fetchone()
                if not pastor:
                    QMessageBox.warning(self, "Not Found", "Pastor not found.")
                    return

                # Total savings
                cursor.execute("""
                    SELECT COALESCE(SUM(amount), 0) AS savings
                    FROM sacco_savings_transactions
                    WHERE pastor_id = %s
                """, (pastor_id,))
                savings = float(cursor.fetchone()["savings"] or 0)

                # Loan info (use correct table + columns)
                cursor.execute("""
                    SELECT COUNT(*) AS total_loans,
                           COALESCE(SUM(total_repayable), 0) AS total_borrowed,
                           COALESCE(SUM(balance), 0) AS total_balance
                    FROM loans
                    WHERE pastor_id = %s
                """, (pastor_id,))
                loan = cursor.fetchone() or {}

                total_loans = loan.get("total_loans", 0) or 0
                total_borrowed = float(loan.get("total_borrowed", 0) or 0)
                total_balance = float(loan.get("total_balance", 0) or 0)

                # Repayment progress (color-coded)
                if total_borrowed > 0:
                    progress = int(((total_borrowed - total_balance) / total_borrowed) * 100)
                    self.loan_progress.setValue(progress)
                    self.loan_progress.show()

                    # 🎨 Dynamic color coding
                    if progress < 25:
                        color = "#d9534f"  # Red (danger)
                    elif progress < 75:
                        color = "#f0ad4e"  # Orange (warning)
                    else:
                        color = "#5cb85c"  # Green (success)

                    self.loan_progress.setStyleSheet(f"""
                        QProgressBar {{
                            border: 1px solid #ccc;
                            border-radius: 5px;
                            text-align: center;
                        }}
                        QProgressBar::chunk {{
                            background-color: {color};
                            width: 20px;
                        }}
                    """)
                else:
                    self.loan_progress.hide()

                # Info text
                loan_text = (
                    f"Total Loans: {total_loans}<br>"
                    f"Borrowed: {total_borrowed:,.2f}<br>"
                    f"Outstanding Balance: {total_balance:,.2f}"
                    if total_loans > 0 else "No active loans"
                )

                self.info_label.setText(
                    f"<b>Member Profile</b><br>"
                    f"<b>Pastor:</b> {pastor['name']} (ID {pastor_id})<br>"
                    f"<b>Allowance:</b> {pastor['allowance']:.2f}<br>"
                    f"<b>Savings:</b> {savings:,.2f}<br>"
                    f"{loan_text}"
                )

                # Enable buttons after loading
                if self.parent_window:
                    self.btn_savings.setEnabled(True)
                    self.btn_loans.setEnabled(True)

                # Update chart visualization
                self.update_chart(savings, total_balance)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load profile:\n{e}")
        finally:
            conn.close()

    # ------------------------------
    # Chart Visualization (green = savings, red = loans)
    # ------------------------------
    def update_chart(self, savings, loan_balance):
        series = QPieSeries()

        if savings > 0:
            s = series.append(f"Savings ({savings:,.2f})", savings)
            s.setBrush(Qt.green)
            s.setLabelBrush(Qt.black)
            s.setToolTip(f"Savings: {savings:,.2f} KES")

        if loan_balance > 0:
            l = series.append(f"Loan Balance ({loan_balance:,.2f})", loan_balance)
            l.setBrush(Qt.red)
            l.setLabelBrush(Qt.black)
            l.setToolTip(f"Outstanding Loan: {loan_balance:,.2f} KES")

        if savings == 0 and loan_balance == 0:
            n = series.append("No Financial Data", 1)
            n.setBrush(Qt.gray)
            n.setLabelBrush(Qt.white)
            n.setToolTip("No data available")

        series.setLabelsVisible(True)

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("💹 Savings vs Loan Balance")
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignBottom)

        self.chart_view.setChart(chart)

    # ------------------------------
    # Navigation
    # ------------------------------
    def goto_savings(self):
        if self.parent_window and self.current_pastor_id:
            self.parent_window.set_default_tab("Savings")

    def goto_loans(self):
        if self.parent_window and self.current_pastor_id:
            self.parent_window.set_default_tab("Loans")
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QComboBox, QMessageBox, QProgressBar
)
from PyQt5.QtChart import QChart, QChartView, QPieSeries
from PyQt5.QtGui import QPainter
from PyQt5.QtCore import Qt
import pymysql
from db.connection import get_connection


class ProfileTab(QWidget):
    def __init__(self, parent_window=None, role="Viewer"):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.current_pastor_id = None
        self.role = role

        layout = QVBoxLayout()
        self.info_label = QLabel("Select a SACCO member to view profile")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet("font-size: 14px; margin-bottom: 10px;")
        layout.addWidget(self.info_label)

        # Member dropdown
        self.member_cb = QComboBox()
        self.member_cb.currentIndexChanged.connect(self.member_selected)
        layout.addWidget(self.member_cb)

        # Buttons
        btn_load = QPushButton("Load Profile")
        btn_load.clicked.connect(self.load_selected_profile)
        layout.addWidget(btn_load)

        if self.parent_window:
            btn_back = QPushButton("← Back to Members")
            btn_back.clicked.connect(lambda: self.parent_window.set_default_tab("Members"))
            layout.addWidget(btn_back)

            self.btn_savings = QPushButton("💰 View Savings")
            self.btn_savings.clicked.connect(self.goto_savings)
            self.btn_savings.setEnabled(False)
            layout.addWidget(self.btn_savings)

            self.btn_loans = QPushButton("📄 View Loans")
            self.btn_loans.clicked.connect(self.goto_loans)
            self.btn_loans.setEnabled(False)
            layout.addWidget(self.btn_loans)

        # --- Progress bar for loan repayment ---
        self.loan_progress = QProgressBar()
        self.loan_progress.setAlignment(Qt.AlignCenter)
        self.loan_progress.setFormat("Loan Repayment: %p%")
        self.loan_progress.hide()
        layout.addWidget(self.loan_progress)

        # --- Chart area ---
        self.chart_view = QChartView()
        self.chart_view.setRenderHint(QPainter.Antialiasing)
        layout.addWidget(self.chart_view)

        self.setLayout(layout)
        self.load_member_dropdown()

    # ------------------------------
    # Load dropdown
    # ------------------------------
    def load_member_dropdown(self):
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Failed to connect to the database.")
            return
        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT p.id, p.name
                    FROM sacco_members sm
                    JOIN pastors p ON sm.pastor_id = p.id
                    ORDER BY p.name ASC
                """)
                rows = cursor.fetchall()
                self.member_cb.clear()
                for r in rows:
                    self.member_cb.addItem(r["name"], r["id"])
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load members:\n{e}")
        finally:
            conn.close()

    def member_selected(self, index):
        if index >= 0:
            self.current_pastor_id = self.member_cb.itemData(index)

    def load_selected_profile(self):
        if not self.current_pastor_id:
            QMessageBox.warning(self, "No Selection", "Please select a SACCO member first.")
            return
        self.load_profile(self.current_pastor_id)

    # ------------------------------
    # Load full profile data
    # ------------------------------
    def load_profile(self, pastor_id: int):
        self.current_pastor_id = pastor_id
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Database connection failed.")
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                # Pastor info
                cursor.execute("SELECT name, allowance FROM pastors WHERE id = %s", (pastor_id,))
                pastor = cursor.fetchone()
                if not pastor:
                    QMessageBox.warning(self, "Not Found", "Pastor not found.")
                    return

                # Total savings
                cursor.execute("""
                    SELECT COALESCE(SUM(amount), 0) AS savings
                    FROM sacco_savings_transactions
                    WHERE pastor_id = %s
                """, (pastor_id,))
                savings = float(cursor.fetchone()["savings"] or 0)

                # Loan info (use correct table + columns)
                cursor.execute("""
                    SELECT COUNT(*) AS total_loans,
                           COALESCE(SUM(total_repayable), 0) AS total_borrowed,
                           COALESCE(SUM(balance), 0) AS total_balance
                    FROM loans
                    WHERE pastor_id = %s
                """, (pastor_id,))
                loan = cursor.fetchone() or {}

                total_loans = loan.get("total_loans", 0) or 0
                total_borrowed = float(loan.get("total_borrowed", 0) or 0)
                total_balance = float(loan.get("total_balance", 0) or 0)

                # Repayment progress (color-coded)
                if total_borrowed > 0:
                    progress = int(((total_borrowed - total_balance) / total_borrowed) * 100)
                    self.loan_progress.setValue(progress)
                    self.loan_progress.show()

                    # 🎨 Dynamic color coding
                    if progress < 25:
                        color = "#d9534f"  # Red (danger)
                    elif progress < 75:
                        color = "#f0ad4e"  # Orange (warning)
                    else:
                        color = "#5cb85c"  # Green (success)

                    self.loan_progress.setStyleSheet(f"""
                        QProgressBar {{
                            border: 1px solid #ccc;
                            border-radius: 5px;
                            text-align: center;
                        }}
                        QProgressBar::chunk {{
                            background-color: {color};
                            width: 20px;
                        }}
                    """)
                else:
                    self.loan_progress.hide()

                # Info text
                loan_text = (
                    f"Total Loans: {total_loans}<br>"
                    f"Borrowed: {total_borrowed:,.2f}<br>"
                    f"Outstanding Balance: {total_balance:,.2f}"
                    if total_loans > 0 else "No active loans"
                )

                self.info_label.setText(
                    f"<b>Member Profile</b><br>"
                    f"<b>Pastor:</b> {pastor['name']} (ID {pastor_id})<br>"
                    f"<b>Allowance:</b> {pastor['allowance']:.2f}<br>"
                    f"<b>Savings:</b> {savings:,.2f}<br>"
                    f"{loan_text}"
                )

                # Enable buttons after loading
                if self.parent_window:
                    self.btn_savings.setEnabled(True)
                    self.btn_loans.setEnabled(True)

                # Update chart visualization
                self.update_chart(savings, total_balance)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load profile:\n{e}")
        finally:
            conn.close()

    # ------------------------------
    # Chart Visualization (green = savings, red = loans)
    # ------------------------------
    def update_chart(self, savings, loan_balance):
        series = QPieSeries()

        if savings > 0:
            s = series.append(f"Savings ({savings:,.2f})", savings)
            s.setBrush(Qt.green)
            s.setLabelBrush(Qt.black)
            s.setToolTip(f"Savings: {savings:,.2f} KES")

        if loan_balance > 0:
            l = series.append(f"Loan Balance ({loan_balance:,.2f})", loan_balance)
            l.setBrush(Qt.red)
            l.setLabelBrush(Qt.black)
            l.setToolTip(f"Outstanding Loan: {loan_balance:,.2f} KES")

        if savings == 0 and loan_balance == 0:
            n = series.append("No Financial Data", 1)
            n.setBrush(Qt.gray)
            n.setLabelBrush(Qt.white)
            n.setToolTip("No data available")

        series.setLabelsVisible(True)

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("💹 Savings vs Loan Balance")
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignBottom)

        self.chart_view.setChart(chart)

    # ------------------------------
    # Navigation
    # ------------------------------
    def goto_savings(self):
        if self.parent_window and self.current_pastor_id:
            self.parent_window.set_default_tab("Savings")

    def goto_loans(self):
        if self.parent_window and self.current_pastor_id:
            self.parent_window.set_default_tab("Loans")

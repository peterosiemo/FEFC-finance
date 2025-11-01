from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QMessageBox
)
from PyQt5.QtCore import Qt
from db.connection import get_connection
import pymysql

from .profile_tab import ProfileTab


class MembersTab(QWidget):
    def __init__(self, parent_window=None, role="Viewer"):
        super().__init__(parent_window)
        self.parent_window = parent_window  # SaccoWindow will pass itself
        self.role = role  # 🔹 store current user's role

        layout = QVBoxLayout()
        self.setLayout(layout)

        # --- Table ---
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Church", "Allowance"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.cellDoubleClicked.connect(self.open_profile)
        layout.addWidget(self.table)

        # --- Buttons ---
        self.btn_refresh = QPushButton("🔄 Refresh Members")
        self.btn_refresh.clicked.connect(self.load_members)
        layout.addWidget(self.btn_refresh)

        # 🧭 Role restriction
        # Viewers can only refresh and view
        if self.role == "Viewer":
            self.btn_refresh.setEnabled(True)  # Viewers can still refresh

        self.load_members()

    def load_members(self):
        """Load pastors who are SACCO members"""
        self.table.setRowCount(0)
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Connection Error", "Could not connect to database")
            return

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute("""
                    SELECT p.id, p.name, c.name AS church_name, p.allowance
                    FROM pastors p
                    JOIN churches c ON p.church_id = c.id
                    WHERE p.is_sacco_member = 1
                    ORDER BY p.id ASC
                """)
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))

                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(row["church_name"]))
                    self.table.setItem(i, 3, QTableWidgetItem(str(row["allowance"])))

        except Exception as e:
            QMessageBox.critical(self, "Database Error", str(e))
        finally:
            conn.close()

    def open_profile(self, row, col):
        """Open profile tab/window for selected member"""
        pastor_id = int(self.table.item(row, 0).text())

        if self.parent_window:
            # Use SaccoWindow's helper to switch + load profile
            self.parent_window.switch_to_profile(pastor_id)
        else:
            # Fallback: open standalone profile
            self.profile = ProfileTab(role=self.role)
            self.profile.load_profile(pastor_id)
            self.profile.show()

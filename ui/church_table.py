#ui/church_table.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QHBoxLayout, QMessageBox, QDialog, QLineEdit, QLabel, QComboBox
)
from db.connection import get_connection


class ChurchForm(QDialog):
    """Popup dialog for adding/updating a church."""
    def __init__(self, parent=None, church=None, regions=None):
        super().__init__(parent)
        self.setWindowTitle("Church Form")
        self.setFixedSize(350, 200)

        self.church = church
        layout = QVBoxLayout()

        self.name_input = QLineEdit()
        self.region_cb = QComboBox()

        if regions:
            for r in regions:
                self.region_cb.addItem(r["name"], r["id"])

        if church:
            self.name_input.setText(church["name"])
            # Preselect region
            idx = self.region_cb.findData(church["region_id"])
            if idx >= 0:
                self.region_cb.setCurrentIndex(idx)

        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save)

        layout.addWidget(QLabel("Church Name"))
        layout.addWidget(self.name_input)
        layout.addWidget(QLabel("Region"))
        layout.addWidget(self.region_cb)
        layout.addWidget(self.save_button)

        self.setLayout(layout)

    def save(self):
        self.name = self.name_input.text().strip()
        self.region_id = self.region_cb.currentData()
        if not self.name:
            QMessageBox.warning(self, "Input Error", "Church name cannot be empty")
            return
        self.accept()


class ChurchTable(QWidget):
    def __init__(self, current_user_role="Viewer"):
        super().__init__()
        self.current_user_role = current_user_role

        self.setWindowTitle("Manage Churches")
        self.setMinimumSize(700, 400)

        layout = QVBoxLayout()
        self.setLayout(layout)

        # --- Table ---
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["ID", "Church Name", "Region"])
        layout.addWidget(self.table)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("Add Church")
        self.add_btn.clicked.connect(self.add_church)
        btn_layout.addWidget(self.add_btn)

        self.update_btn = QPushButton("Update Selected")
        self.update_btn.clicked.connect(self.update_church)
        btn_layout.addWidget(self.update_btn)

        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.clicked.connect(self.delete_church)
        btn_layout.addWidget(self.delete_btn)

        layout.addLayout(btn_layout)

        # 🔒 Role restriction
        is_admin = self.current_user_role == "Admin"
        self.add_btn.setEnabled(is_admin)
        self.update_btn.setEnabled(is_admin)
        self.delete_btn.setEnabled(is_admin)

        # --- Load data ---
        self.load_churches()

    # -------------------------
    # Database Methods
    # -------------------------
    def load_churches(self):
        self.table.setRowCount(0)
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT c.id, c.name, r.name AS region, r.id AS region_id
                    FROM churches c
                    JOIN regions r ON c.region_id = r.id
                    ORDER BY c.id ASC
                """)
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(row["region"]))
        finally:
            conn.close()

    def get_regions(self):
        conn = get_connection()
        regions = []
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT id, name FROM regions ORDER BY name ASC")
                regions = cursor.fetchall()
        finally:
            conn.close()
        return regions

    def add_church(self):
        dialog = ChurchForm(self, regions=self.get_regions())
        if dialog.exec_() == QDialog.Accepted:
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO churches (name, region_id) VALUES (%s, %s)",
                        (dialog.name, dialog.region_id),
                    )
                    conn.commit()
                QMessageBox.information(self, "Success", f"Church '{dialog.name}' added ✅")
                self.load_churches()
            finally:
                conn.close()

    def update_church(self):
        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a church to update")
            return
        church_id = self.table.item(selected, 0).text()
        current_name = self.table.item(selected, 1).text()

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT region_id FROM churches WHERE id=%s", (church_id,))
                row = cursor.fetchone()
                region_id = row["region_id"]
        finally:
            conn.close()

        dialog = ChurchForm(
            self,
            church={"id": church_id, "name": current_name, "region_id": region_id},
            regions=self.get_regions()
        )
        if dialog.exec_() == QDialog.Accepted:
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "UPDATE churches SET name=%s, region_id=%s WHERE id=%s",
                        (dialog.name, dialog.region_id, church_id),
                    )
                    conn.commit()
                QMessageBox.information(self, "Updated", "Church updated successfully ✅")
                self.load_churches()
            finally:
                conn.close()

    def delete_church(self):
        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a church to delete")
            return
        church_id = self.table.item(selected, 0).text()
        confirm = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete church ID {church_id}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.No:
            return
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM churches WHERE id=%s", (church_id,))
                conn.commit()
            QMessageBox.information(self, "Deleted", "Church deleted successfully 🗑️")
            self.load_churches()
        finally:
            conn.close()

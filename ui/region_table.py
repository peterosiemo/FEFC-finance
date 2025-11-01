from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHBoxLayout,
    QMessageBox, QDialog, QLineEdit
)
from db.connection import get_connection


class RegionForm(QDialog):
    def __init__(self, parent=None, region=None):
        super().__init__(parent)
        self.setWindowTitle("Region Form")
        self.setFixedSize(300, 150)

        self.region = region
        layout = QVBoxLayout()

        self.name_input = QLineEdit()
        if region:
            self.name_input.setText(region["name"])

        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save)

        layout.addWidget(QLabel("Region Name"))
        layout.addWidget(self.name_input)
        layout.addWidget(self.save_button)
        self.setLayout(layout)

    def save(self):
        self.name = self.name_input.text().strip()
        if not self.name:
            QMessageBox.warning(self, "Input Error", "Region name cannot be empty")
            return
        self.accept()


class RegionTable(QWidget):
    def __init__(self, current_user_role="Viewer"):
        super().__init__()
        self.current_user_role = current_user_role

        self.setWindowTitle("Manage Regions")
        self.setMinimumSize(600, 400)

        self.layout = QVBoxLayout()
        self.setLayout(self.layout)

        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(["ID", "Region Name"])
        self.layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("Add Region")
        self.add_btn.clicked.connect(self.add_region)
        btn_layout.addWidget(self.add_btn)

        self.update_btn = QPushButton("Update Selected")
        self.update_btn.clicked.connect(self.update_region)
        btn_layout.addWidget(self.update_btn)

        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.clicked.connect(self.delete_region)
        btn_layout.addWidget(self.delete_btn)

        self.layout.addLayout(btn_layout)

        # 🔒 Role restriction
        is_admin = self.current_user_role == "Admin"
        self.add_btn.setEnabled(is_admin)
        self.update_btn.setEnabled(is_admin)
        self.delete_btn.setEnabled(is_admin)

        self.load_regions()

    def load_regions(self):
        self.table.setRowCount(0)
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT id, name FROM regions ORDER BY id ASC")
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
        finally:
            conn.close()

    def add_region(self):
        if self.current_user_role != "Admin":
            QMessageBox.warning(self, "Access Denied", "Only Admin can add regions")
            return
        dialog = RegionForm(self)
        if dialog.exec_() == QDialog.Accepted:
            name = dialog.name
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("INSERT INTO regions (name) VALUES (%s)", (name,))
                    conn.commit()
                QMessageBox.information(self, "Success", f"Region '{name}' added ✅")
                self.load_regions()
            finally:
                conn.close()

    def update_region(self):
        if self.current_user_role != "Admin":
            QMessageBox.warning(self, "Access Denied", "Only Admin can update regions")
            return
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a region to update")
            return
        region_id = self.table.item(row, 0).text()
        current_name = self.table.item(row, 1).text()
        dialog = RegionForm(self, region={"id": region_id, "name": current_name})
        if dialog.exec_() == QDialog.Accepted:
            new_name = dialog.name
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("UPDATE regions SET name=%s WHERE id=%s", (new_name, region_id))
                    conn.commit()
                QMessageBox.information(self, "Updated", "Region updated successfully ✅")
                self.load_regions()
            finally:
                conn.close()

    def delete_region(self):
        if self.current_user_role != "Admin":
            QMessageBox.warning(self, "Access Denied", "Only Admin can delete regions")
            return
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a region to delete")
            return
        region_id = self.table.item(row, 0).text()
        confirm = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete region ID {region_id}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.No:
            return
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM regions WHERE id=%s", (region_id,))
                conn.commit()
            QMessageBox.information(self, "Deleted", "Region deleted successfully 🗑️")
            self.load_regions()
        finally:
            conn.close()

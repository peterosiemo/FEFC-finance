from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QHBoxLayout, QMessageBox, QDialog, QLineEdit, QLabel, QComboBox, QCheckBox
)
from db.connection import get_connection


class PastorForm(QDialog):
    """Popup dialog for adding/updating a pastor."""
    def __init__(self, parent=None, pastor=None, churches=None):
        super().__init__(parent)
        self.setWindowTitle("Pastor Form")
        self.setFixedSize(400, 280)

        self.pastor = pastor
        layout = QVBoxLayout()

        # Name
        self.name_input = QLineEdit()
        layout.addWidget(QLabel("Pastor Name"))
        layout.addWidget(self.name_input)

        # Allowance
        self.allowance_input = QLineEdit()
        layout.addWidget(QLabel("Allowance"))
        layout.addWidget(self.allowance_input)

        # Church
        self.church_cb = QComboBox()
        if churches:
            for c in churches:
                self.church_cb.addItem(c["name"], c["id"])
        layout.addWidget(QLabel("Church"))
        layout.addWidget(self.church_cb)

        # SACCO member
        self.sacco_checkbox = QCheckBox("SACCO Member")
        layout.addWidget(self.sacco_checkbox)

        # Pre-fill if editing
        if pastor:
            self.name_input.setText(pastor["name"])
            self.allowance_input.setText(str(pastor["allowance"]))
            idx = self.church_cb.findData(pastor["church_id"])
            if idx >= 0:
                self.church_cb.setCurrentIndex(idx)
            self.sacco_checkbox.setChecked(bool(pastor["is_sacco_member"]))

        # Save button
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save)
        layout.addWidget(self.save_button)

        self.setLayout(layout)

    def save(self):
        """Validate and accept form input."""
        self.name = self.name_input.text().strip()
        self.allowance = self.allowance_input.text().strip()
        self.church_id = self.church_cb.currentData()
        self.is_sacco_member = 1 if self.sacco_checkbox.isChecked() else 0

        if not self.name or not self.allowance:
            QMessageBox.warning(self, "Input Error", "Name and Allowance are required")
            return

        try:
            self.allowance = float(self.allowance)
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Allowance must be a number")
            return

        if self.allowance < 0:
            QMessageBox.warning(self, "Input Error", "Allowance cannot be negative")
            return

        self.accept()


class PastorTable(QWidget):
    """Main table for managing pastors."""
    def __init__(self, current_user_role="Viewer"):
        super().__init__()
        self.current_user_role = current_user_role

        self.setWindowTitle("Manage Pastors")
        self.setMinimumSize(900, 500)

        layout = QVBoxLayout()
        self.setLayout(layout)

        # --- Table ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Name", "Allowance", "Church", "SACCO Member"]
        )
        layout.addWidget(self.table)

        # --- Buttons ---
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("Add Pastor")
        self.add_btn.clicked.connect(self.add_pastor)
        btn_layout.addWidget(self.add_btn)

        self.update_btn = QPushButton("Update Selected")
        self.update_btn.clicked.connect(self.update_pastor)
        btn_layout.addWidget(self.update_btn)

        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.clicked.connect(self.delete_pastor)
        btn_layout.addWidget(self.delete_btn)

        layout.addLayout(btn_layout)

        # 🔒 Role restriction
        is_admin = self.current_user_role == "Admin"
        self.add_btn.setEnabled(is_admin)
        self.update_btn.setEnabled(is_admin)
        self.delete_btn.setEnabled(is_admin)

        # --- Load data ---
        self.load_pastors()

    # --------------------------
    # Data helpers
    # --------------------------
    def get_churches(self):
        """Fetch all churches for dropdowns."""
        conn = get_connection()
        churches = []
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT id, name FROM churches ORDER BY name ASC")
                churches = cursor.fetchall()
        finally:
            conn.close()
        return churches

    def load_pastors(self):
        """Load pastors into the table."""
        self.table.setRowCount(0)
        conn = get_connection()
        if not conn:
            return
        try:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT p.id, p.name, p.allowance, p.is_sacco_member,
                           c.name AS church, c.id AS church_id
                    FROM pastors p
                    JOIN churches c ON p.church_id = c.id
                    ORDER BY p.id ASC
                """)
                rows = cursor.fetchall()
                self.table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["name"]))
                    self.table.setItem(i, 2, QTableWidgetItem(str(row["allowance"])))
                    self.table.setItem(i, 3, QTableWidgetItem(row["church"]))
                    self.table.setItem(
                        i, 4,
                        QTableWidgetItem("Yes" if row["is_sacco_member"] else "No")
                    )
        finally:
            conn.close()

        self.table.resizeColumnsToContents()

    # --------------------------
    # CRUD
    # --------------------------
    def add_pastor(self):
        dialog = PastorForm(self, churches=self.get_churches())
        if dialog.exec_() == QDialog.Accepted:
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO pastors (name, allowance, church_id, is_sacco_member, active)
                        VALUES (%s, %s, %s, %s, 1)
                    """, (dialog.name, dialog.allowance, dialog.church_id, dialog.is_sacco_member))
                    pastor_id = cursor.lastrowid

                    # Sync SACCO members table
                    if dialog.is_sacco_member:
                        cursor.execute(
                            "INSERT IGNORE INTO sacco_members (pastor_id) VALUES (%s)",
                            (pastor_id,)
                        )

                    conn.commit()
                QMessageBox.information(self, "Success", f"Pastor '{dialog.name}' added ✅")
                self.load_pastors()
            finally:
                conn.close()

    def update_pastor(self):
        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a pastor to update")
            return

        pastor_id = self.table.item(selected, 0).text()
        current_name = self.table.item(selected, 1).text()
        allowance = self.table.item(selected, 2).text()

        # Fetch church_id and sacco status
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT church_id, is_sacco_member FROM pastors WHERE id=%s", (pastor_id,))
                row = cursor.fetchone()
                church_id = row["church_id"]
                is_sacco_member = row["is_sacco_member"]
        finally:
            conn.close()

        dialog = PastorForm(
            self,
            pastor={"id": pastor_id, "name": current_name, "allowance": allowance,
                    "church_id": church_id, "is_sacco_member": is_sacco_member},
            churches=self.get_churches()
        )

        if dialog.exec_() == QDialog.Accepted:
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        UPDATE pastors
                        SET name=%s, allowance=%s, church_id=%s, is_sacco_member=%s
                        WHERE id=%s
                    """, (dialog.name, dialog.allowance, dialog.church_id,
                          dialog.is_sacco_member, pastor_id))

                    # Sync SACCO members table
                    if dialog.is_sacco_member:
                        cursor.execute(
                            "INSERT IGNORE INTO sacco_members (pastor_id) VALUES (%s)",
                            (pastor_id,)
                        )
                    else:
                        cursor.execute("DELETE FROM sacco_members WHERE pastor_id=%s", (pastor_id,))

                    conn.commit()
                QMessageBox.information(self, "Updated", "Pastor updated successfully ✅")
                self.load_pastors()
            finally:
                conn.close()

    def delete_pastor(self):
        selected = self.table.currentRow()
        if selected < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a pastor to delete")
            return

        pastor_id = self.table.item(selected, 0).text()
        confirm = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete pastor ID {pastor_id}? This will also remove their SACCO record if any.",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.No:
            return

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM pastors WHERE id=%s", (pastor_id,))
                cursor.execute("DELETE FROM sacco_members WHERE pastor_id=%s", (pastor_id,))
                conn.commit()
            QMessageBox.information(self, "Deleted", "Pastor deleted successfully 🗑️")
            self.load_pastors()
        finally:
            conn.close()

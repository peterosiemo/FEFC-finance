from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHBoxLayout, QDialog, QLineEdit, QLabel, QComboBox,
    QMessageBox
)
from db.connection import get_connection
from db.auth import hash_password
import pymysql


class UserForm(QDialog):
    """Popup dialog for adding/updating a user."""
    def __init__(self, parent=None, user=None):
        super().__init__(parent)
        self.setWindowTitle("User Form")
        self.setFixedSize(400, 250)

        self.user = user
        layout = QVBoxLayout()

        # Username
        layout.addWidget(QLabel("Username"))
        self.username_input = QLineEdit()
        layout.addWidget(self.username_input)

        # Password (optional on edit)
        layout.addWidget(QLabel("Password"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.password_input)

        # Role
        layout.addWidget(QLabel("Role"))
        self.role_cb = QComboBox()
        self.role_cb.addItems(["Admin", "Finance", "Viewer"])
        layout.addWidget(self.role_cb)

        # Status
        layout.addWidget(QLabel("Status"))
        self.status_cb = QComboBox()
        self.status_cb.addItems(["Active", "Inactive"])
        layout.addWidget(self.status_cb)

        # Pre-fill if editing
        if user:
            self.username_input.setText(user["username"])
            self.role_cb.setCurrentText(user["role"])
            self.status_cb.setCurrentText(user["status"])

        # Save button
        save_btn = QPushButton("💾 Save")
        save_btn.clicked.connect(self.save)
        layout.addWidget(save_btn)

        self.setLayout(layout)

    def save(self):
        """Validate form input."""
        self.username = self.username_input.text().strip()
        self.password = self.password_input.text().strip()
        self.role = self.role_cb.currentText()
        self.status = self.status_cb.currentText()

        if not self.username:
            QMessageBox.warning(self, "Error", "Username required")
            return

        if not self.user and not self.password:
            QMessageBox.warning(self, "Error", "Password required for new users")
            return

        self.accept()


class UserTable(QWidget):
    def __init__(self, current_user_role="Viewer"):
        super().__init__()
        self.current_user_role = current_user_role
        self.setWindowTitle("User Management")
        self.setMinimumSize(800, 500)

        layout = QVBoxLayout(self)

        # -------------------------------
        # 🔍 Search & Filter Row
        # -------------------------------
        filter_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by username...")

        self.role_filter = QComboBox()
        self.role_filter.addItems(["All Roles", "Admin", "Finance", "Viewer"])

        self.status_filter = QComboBox()
        self.status_filter.addItems(["All Statuses", "Active", "Inactive"])

        btn_search = QPushButton("🔍 Filter")
        btn_search.clicked.connect(self.apply_filters)

        btn_clear = QPushButton("❌ Clear")
        btn_clear.clicked.connect(self.clear_filters)

        filter_layout.addWidget(QLabel("Filters:"))
        filter_layout.addWidget(self.search_input)
        filter_layout.addWidget(self.role_filter)
        filter_layout.addWidget(self.status_filter)
        filter_layout.addWidget(btn_search)
        filter_layout.addWidget(btn_clear)
        layout.addLayout(filter_layout)

        # -------------------------------
        # 🧾 User Table
        # -------------------------------
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Username", "Role", "Status", "Last Login"])
        layout.addWidget(self.table)

        # -------------------------------
        # ⚙️ Action Buttons
        # -------------------------------
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("➕ Add User")
        self.add_btn.clicked.connect(self.add_user)
        btn_layout.addWidget(self.add_btn)

        self.update_btn = QPushButton("✏️ Edit Selected")
        self.update_btn.clicked.connect(self.update_user)
        btn_layout.addWidget(self.update_btn)

        self.delete_btn = QPushButton("🗑️ Delete Selected")
        self.delete_btn.clicked.connect(self.delete_user)
        btn_layout.addWidget(self.delete_btn)

        # 🔐 Reset password button
        self.reset_btn = QPushButton("🔑 Reset Password")
        self.reset_btn.clicked.connect(self.reset_password)
        btn_layout.addWidget(self.reset_btn)

        layout.addLayout(btn_layout)

        # 🔒 Restrict non-admin users
        if self.current_user_role != "Admin":
            self.add_btn.setEnabled(False)
            self.update_btn.setEnabled(False)
            self.delete_btn.setEnabled(False)
            self.reset_btn.setEnabled(False)

        self.load_users()

    
    def load_users(self, username_filter=None, role_filter=None, status_filter=None):
        self.table.setRowCount(0)
        conn = get_connection()
        if not conn:
            QMessageBox.warning(self, "Error", "Database connection failed.")
            return

        query = "SELECT id, username, role, status, last_login FROM users WHERE 1=1"
        params = []

        if username_filter:
            query += " AND username LIKE %s"
            params.append(f"%{username_filter}%")
        if role_filter and role_filter != "All Roles":
            query += " AND role = %s"
            params.append(role_filter)
        if status_filter and status_filter != "All Statuses":
            query += " AND status = %s"
            params.append(status_filter)

        query += " ORDER BY id ASC"

        try:
            with conn.cursor(pymysql.cursors.DictCursor) as cursor:
                cursor.execute(query, params)
                rows = cursor.fetchall()

                self.table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    self.table.setItem(i, 0, QTableWidgetItem(str(row["id"])))
                    self.table.setItem(i, 1, QTableWidgetItem(row["username"]))
                    self.table.setItem(i, 2, QTableWidgetItem(row["role"]))
                    self.table.setItem(i, 3, QTableWidgetItem(row["status"]))
                    self.table.setItem(i, 4, QTableWidgetItem(str(row.get("last_login", ""))))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load users:\n{e}")
        finally:
            conn.close()

    # ---------------------------
    # Apply filters
    # ---------------------------
    def apply_filters(self):
        username = self.search_input.text().strip()
        role = self.role_filter.currentText()
        status = self.status_filter.currentText()
        self.load_users(username, role, status)

    # ---------------------------
    # Clear filters
    # ---------------------------
    def clear_filters(self):
        self.search_input.clear()
        self.role_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)
        self.load_users()

    # ---------------------------
    # Add user
    # ---------------------------
    def add_user(self):
        dialog = UserForm(self)
        if dialog.exec_() == QDialog.Accepted:
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO users (username, password_hash, role, status)
                        VALUES (%s, %s, %s, %s)
                    """, (dialog.username, hash_password(dialog.password), dialog.role, dialog.status))
                    conn.commit()
                QMessageBox.information(self, "Success", "✅ User added successfully.")
                self.load_users()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to add user:\n{e}")
            finally:
                conn.close()

    # ---------------------------
    # Update user
    # ---------------------------
    def update_user(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Error", "Select a user first.")
            return

        user_id = int(self.table.item(row, 0).text())
        username = self.table.item(row, 1).text()
        role = self.table.item(row, 2).text()
        status = self.table.item(row, 3).text()

        dialog = UserForm(self, user={"id": user_id, "username": username, "role": role, "status": status})
        if dialog.exec_() == QDialog.Accepted:
            conn = get_connection()
            try:
                with conn.cursor() as cursor:
                    if dialog.password:
                        cursor.execute("""
                            UPDATE users
                            SET username=%s, password_hash=%s, role=%s, status=%s
                            WHERE id=%s
                        """, (dialog.username, hash_password(dialog.password), dialog.role, dialog.status, user_id))
                    else:
                        cursor.execute("""
                            UPDATE users
                            SET username=%s, role=%s, status=%s
                            WHERE id=%s
                        """, (dialog.username, dialog.role, dialog.status, user_id))
                    conn.commit()
                QMessageBox.information(self, "Success", "✅ User updated successfully.")
                self.load_users()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to update user:\n{e}")
            finally:
                conn.close()

    # ---------------------------
    # Delete user
    # ---------------------------
    def delete_user(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Error", "Select a user first.")
            return

        user_id = int(self.table.item(row, 0).text())
        confirm = QMessageBox.question(
            self, "Confirm Delete", f"Are you sure you want to delete user ID {user_id}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.No:
            return

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM users WHERE id=%s", (user_id,))
                conn.commit()
            QMessageBox.information(self, "Deleted", "🗑️ User deleted successfully.")
            self.load_users()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to delete user:\n{e}")
        finally:
            conn.close()
    # ---------------------------
    # 🔑 Reset Password (Admin only)
    # ---------------------------
    def reset_password(self):
        """Admin can reset a user’s password manually."""
        if self.current_user_role != "Admin":
            QMessageBox.warning(self, "Permission Denied", "Only Admins can reset passwords.")
            return

        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Error", "Select a user first.")
            return

        user_id = int(self.table.item(row, 0).text())
        username = self.table.item(row, 1).text()

        # Confirm intention
        confirm = QMessageBox.question(
            self,
            "Confirm Password Reset",
            f"Are you sure you want to reset the password for user '{username}'?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if confirm == QMessageBox.No:
            return

        # Ask for new password
        new_password, ok = QInputDialog.getText(self, "New Password", f"Enter a new password for '{username}':")
        if not ok or not new_password.strip():
            QMessageBox.information(self, "Cancelled", "Password reset cancelled.")
            return

        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE users SET password_hash=%s WHERE id=%s",
                    (hash_password(new_password.strip()), user_id),
                )
                conn.commit()
            QMessageBox.information(self, "Success", f"Password reset successfully for '{username}'.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to reset password:\n{e}")
        finally:
            conn.close()

# ui/login_window.py
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox
)
from PyQt5.QtCore import Qt
from db.auth import authenticate
from db.connection import get_connection
import pymysql


class LoginWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔐 FEFC Finance - Login")
        self.setFixedSize(320, 220)

        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignCenter)

        title = QLabel("FEFC Finance Login")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #002244; margin-bottom: 10px;")
        layout.addWidget(title, alignment=Qt.AlignCenter)

        # Username field
        layout.addWidget(QLabel("Username:"))
        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Enter username")
        layout.addWidget(self.username_input)

        # Password field
        layout.addWidget(QLabel("Password:"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setPlaceholderText("Enter password")
        layout.addWidget(self.password_input)

        # Login button
        self.login_btn = QPushButton("Login")
        self.login_btn.setStyleSheet("""
            QPushButton {
                background-color: #002244;
                color: white;
                border-radius: 5px;
                padding: 8px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #990000;
            }
        """)
        self.login_btn.clicked.connect(self.handle_login)
        layout.addWidget(self.login_btn)

        self.setLayout(layout)

        self.user = None  # Holds authenticated user info after successful login

    def handle_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()

        if not username or not password:
            QMessageBox.warning(self, "Error", "Please enter both username and password.")
            return

        user = authenticate(username, password)
        if not user:
            QMessageBox.critical(self, "Login Failed", "Invalid credentials or inactive user.")
            return

        # Check user status
        if user["status"] != "Active":
            QMessageBox.warning(self, "Access Denied", "This account is inactive. Contact an administrator.")
            return

        # Record login time
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user["id"],))
                conn.commit()
        except pymysql.MySQLError as e:
            print("Warning: Failed to update last_login:", e)
        finally:
            if conn:
                conn.close()

        # Success
        self.user = user
        QMessageBox.information(self, "Welcome", f"Hello {user['username']} ({user['role']}) 👋")
        self.accept()

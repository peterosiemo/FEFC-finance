# main.py
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QStackedWidget, QLabel, QFrame, QDialog, QMessageBox
)
from PyQt5.QtCore import Qt
import sys

# Import UI modules
from ui.region_table import RegionTable
from ui.church_table import ChurchTable
from ui.pastor_table import PastorTable
from ui.payroll_window import PayrollWindow
from ui.sacco_window import SaccoWindow
from ui.obligations_tab import ObligationsTab
from ui.user_table import UserTable
from ui.login_window import LoginWindow


class Dashboard(QMainWindow):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.setWindowTitle("FEFC Finance Management System")
        self.setGeometry(150, 80, 1200, 700)

        # --- Central layout ---
        central = QWidget()
        layout = QHBoxLayout(central)
        self.setCentralWidget(central)

        # --- Sidebar ---
        sidebar = QFrame()
        sidebar.setFixedWidth(240)
        sidebar.setStyleSheet("""
            QFrame {
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 #002244, stop:1 #990000
                );
            }
            QPushButton {
                color: white;
                background: transparent;
                border: none;
                text-align: left;
                padding: 10px 20px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: rgba(255,255,255,0.2);
            }
            QLabel#user_info {
                color: #fff;
                font-weight: bold;
                font-size: 13px;
                padding: 10px 15px;
                background-color: rgba(255,255,255,0.1);
                border-radius: 8px;
                margin: 10px;
            }
        """)

        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(0, 20, 0, 0)
        side_layout.setSpacing(10)

        # --- User info at top ---
        user_info = QLabel(f"👤 {self.user['username']}\nRole: {self.user['role']}")
        user_info.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        user_info.setObjectName("user_info")
        side_layout.addWidget(user_info)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFrameShadow(QFrame.Sunken)
        sep.setStyleSheet("color: rgba(255,255,255,0.3); margin: 10px;")
        side_layout.addWidget(sep)

        # --- Navigation Buttons ---
        self.btn_regions = QPushButton("🏙️ Regions")
        self.btn_churches = QPushButton("⛪ Churches")
        self.btn_pastors = QPushButton("👤 Pastors")
        self.btn_obligations = QPushButton("📄 Obligations")
        self.btn_payroll = QPushButton("💰 Payroll")
        self.btn_sacco = QPushButton("💳 SACCO")
        self.btn_users = QPushButton("👥 Users (Admin Only)")

        # --- Always visible for all roles ---
        for btn in [self.btn_regions, self.btn_churches, self.btn_pastors, self.btn_obligations]:
            side_layout.addWidget(btn)

        # --- Finance & Admin Only ---
        if self.user["role"] in ["Admin", "Finance"]:
            side_layout.addWidget(self.btn_payroll)

        # --- Admin Only ---
        if self.user["role"] == "Admin":
            side_layout.addWidget(self.btn_sacco)
            side_layout.addWidget(self.btn_users)

        side_layout.addStretch()

        # --- Right Panel ---
        self.stack = QStackedWidget()
        welcome = QLabel(f"Welcome, {self.user['username']} ({self.user['role']})")
        welcome.setAlignment(Qt.AlignCenter)
        welcome.setStyleSheet("font-size: 18px; font-weight: bold;")
        self.stack.addWidget(welcome)

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, stretch=1)

        # --- Connect buttons ---
        self.btn_regions.clicked.connect(lambda: self.load_widget(RegionTable(current_user_role=self.user["role"])))
        self.btn_churches.clicked.connect(lambda: self.load_widget(ChurchTable(current_user_role=self.user["role"])))
        self.btn_pastors.clicked.connect(lambda: self.load_widget(PastorTable(current_user_role=self.user["role"])))
        self.btn_obligations.clicked.connect(lambda: self.load_widget(ObligationsTab()))

        # Payroll — Admin + Finance
        if self.user["role"] in ["Admin", "Finance"]:
            self.btn_payroll.clicked.connect(lambda: self.load_widget(PayrollWindow(current_user_role=self.user["role"])))
        else:
            self.btn_payroll.clicked.connect(lambda: self.show_access_denied("Payroll"))

        # SACCO — Admin only
        if self.user["role"] == "Admin":
            self.btn_sacco.clicked.connect(lambda: self.load_widget(SaccoWindow(current_user_role=self.user["role"])))
        else:
            self.btn_sacco.clicked.connect(lambda: self.show_access_denied("SACCO"))

        # Users — Admin only
        if self.user["role"] == "Admin":
            self.btn_users.clicked.connect(lambda: self.load_widget(UserTable(current_user_role=self.user["role"])))
        else:
            self.btn_users.clicked.connect(lambda: self.show_access_denied("User Management"))

    # -----------------------------
    # Helper: Load selected module
    # -----------------------------
    def load_widget(self, widget):
        """Replace the main content with selected module"""
        self.stack.addWidget(widget)
        self.stack.setCurrentWidget(widget)

    # -----------------------------
    # Helper: Access restriction message
    # -----------------------------
    def show_access_denied(self, module_name):
        QMessageBox.warning(self, "Access Denied", f"You do not have permission to access {module_name}.")


# --- App entry point ---
if __name__ == "__main__":
    app = QApplication(sys.argv)

    login = LoginWindow()
    if login.exec_() == QDialog.Accepted and login.user:
        window = Dashboard(user=login.user)
        window.show()
        sys.exit(app.exec_())
    else:
        sys.exit(0)

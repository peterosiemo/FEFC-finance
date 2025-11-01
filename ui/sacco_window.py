# ui/sacco_window.py
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QTabWidget
from .loans_tab import LoansTab
from .savings_tab import SavingsTab
from .members_tab import MembersTab
from .profile_tab import ProfileTab
from .sacco_overview_tab import SaccoOverviewTab
from .sacco_income_tab import SaccoIncomeTab
from .sacco_expenditures_tab import SaccoExpendituresTab


class SaccoWindow(QWidget):
    def __init__(self, current_user_role="Viewer", default_tab=None):
        super().__init__()
        self.current_user_role = current_user_role
        self.setObjectName("SaccoWindow")

        # --- Styles ---
        self.setStyleSheet("""
            QWidget#SaccoWindow {
                background: #f4f6f9;
            }
            QTabWidget::pane {
                border: 1px solid #002244;
                background: white;
            }
            QTabBar::tab {
                background: #002244;
                color: white;
                padding: 8px 16px;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
            }
            QTabBar::tab:selected {
                background: #990000;
            }
        """)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()

        # ✅ Initialize tabs
        self.members_tab = MembersTab(parent_window=self, role=self.current_user_role)
        self.savings_tab = SavingsTab(role=self.current_user_role)
        self.loans_tab = LoansTab(role=self.current_user_role)
        self.profile_tab = ProfileTab(parent_window=self, role=self.current_user_role)
        self.overview_tab = SaccoOverviewTab(role=self.current_user_role)
        self.income_tab = SaccoIncomeTab(role=self.current_user_role)
        self.expenditures_tab = SaccoExpendituresTab(role=self.current_user_role)

        # ✅ Add tabs to widget
        self.tabs.addTab(self.overview_tab, "Overview")
        self.tabs.addTab(self.members_tab, "Members")
        self.tabs.addTab(self.savings_tab, "Savings")
        self.tabs.addTab(self.loans_tab, "Loans")
        self.tabs.addTab(self.income_tab, "Income")
        self.tabs.addTab(self.expenditures_tab, "Expenditures")
        self.tabs.addTab(self.profile_tab, "Profile")

        layout.addWidget(self.tabs)

        # ✅ Connect signals for live overview updates
        self.income_tab.data_updated.connect(self.overview_tab.refresh_overview)
        self.expenditures_tab.data_updated.connect(self.overview_tab.refresh_overview)

        if default_tab:
            self.set_default_tab(default_tab)

    # --- Helper methods ---
    def set_default_tab(self, tab_name: str):
        """Switch to a tab by name."""
        name_to_index = {
            "Overview": 0,
            "Members": 1,
            "Savings": 2,
            "Loans": 3,
            "Income": 4,
            "Expenditures": 5,
            "Profile": 6,
        }
        index = name_to_index.get(tab_name)
        if index is not None:
            self.tabs.setCurrentIndex(index)

    def switch_to_profile(self, pastor_id: int):
        """Programmatically open a pastor’s SACCO profile."""
        self.profile_tab.load_profile(pastor_id)
        self.set_default_tab("Profile")

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QTableWidget, QTableWidgetItem
)
from models.region_model import RegionModel


class RegionsUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manage Regions")
        print("RegionsUI initialized")

        # Layouts
        layout = QVBoxLayout()
        form_layout = QHBoxLayout()

        # Input fields
        self.region_input = QLineEdit()
        self.region_input.setPlaceholderText("Enter region name")

        self.contact_input = QLineEdit()
        self.contact_input.setPlaceholderText("Enter contact info")

        # Buttons
        self.add_btn = QPushButton("Add Region")
        self.update_btn = QPushButton("Update Selected")
        self.delete_btn = QPushButton("Delete Selected")
        self.refresh_btn = QPushButton("Refresh")

        form_layout.addWidget(self.region_input)
        form_layout.addWidget(self.contact_input)
        form_layout.addWidget(self.add_btn)
        form_layout.addWidget(self.update_btn)
        form_layout.addWidget(self.delete_btn)
        form_layout.addWidget(self.refresh_btn)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["ID", "Region Name", "Contact Info"])
        self.table.setSelectionBehavior(self.table.SelectRows)

        layout.addLayout(form_layout)
        layout.addWidget(self.table)
        self.setLayout(layout)

        # Events
        self.add_btn.clicked.connect(self.add_region)
        self.update_btn.clicked.connect(self.update_region)
        self.delete_btn.clicked.connect(self.delete_region)
        self.refresh_btn.clicked.connect(self.load_regions)

        # New: Auto-fill fields on row selection
        self.table.cellClicked.connect(self.fill_inputs_from_selection)

        # Load data initially
        self.load_regions()

    def load_regions(self):
        try:
            print("Loading regions...")
            self.table.setRowCount(0)
            regions = RegionModel.get_all_regions()
            print(f"Regions fetched: {regions}")

            for row_num, region in enumerate(regions):
                self.table.insertRow(row_num)
                self.table.setItem(row_num, 0, QTableWidgetItem(str(region["id"])))
                self.table.setItem(row_num, 1, QTableWidgetItem(region["name"]))
                self.table.setItem(row_num, 2, QTableWidgetItem(region["contact_info"]))
        except Exception as e:
            print("Error loading regions:", e)

    def add_region(self):
        name = self.region_input.text().strip()
        contact = self.contact_input.text().strip()
        if name:
            print(f"Adding region: {name}")
            RegionModel.add_region(name, contact)
            self.region_input.clear()
            self.contact_input.clear()
            self.load_regions()

    def update_region(self):
        selected = self.table.currentRow()
        if selected >= 0:
            region_id = int(self.table.item(selected, 0).text())
            name = self.region_input.text().strip()
            contact = self.contact_input.text().strip()
            if name:
                print(f"Updating region {region_id} to {name}, {contact}")
                RegionModel.update_region(region_id, name, contact)
                self.load_regions()

    def delete_region(self):
        selected = self.table.currentRow()
        if selected >= 0:
            region_id = int(self.table.item(selected, 0).text())
            print(f"Deleting region {region_id}")
            RegionModel.delete_region(region_id)
            self.load_regions()

    def fill_inputs_from_selection(self, row, column):
        """Auto-fill text boxes when a row is clicked"""
        region_id = self.table.item(row, 0).text()
        region_name = self.table.item(row, 1).text()
        contact_info = self.table.item(row, 2).text()

        print(f"Selected row: {region_id}, {region_name}, {contact_info}")

        self.region_input.setText(region_name)
        self.contact_input.setText(contact_info)

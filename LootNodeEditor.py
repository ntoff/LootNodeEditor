import json
import os
from PyQt5.QtWidgets import (QApplication, QMainWindow, QTreeWidget, QTreeWidgetItem,
                            QVBoxLayout, QWidget, QMenu, QFileDialog, QMessageBox, QInputDialog,
                            QAction, QDialog, QFormLayout, QLineEdit, QDialogButtonBox, QCompleter,
                            QListView, QStyledItemDelegate)
from PyQt5.QtGui import QFont, QFontMetrics
from PyQt5.QtCore import Qt, QSize

class CompleterDelegate(QStyledItemDelegate):
    """Delegate for customizing completer popup size"""
    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        text = index.data(Qt.DisplayRole)
        font_metrics = QFontMetrics(option.font)
        width = font_metrics.boundingRect(text).width()
        return QSize(width, size.height())

class JsonTreeViewer(QMainWindow):
    # Constants
    NAME_COLUMN = 0
    ACTION_COLUMN = 1
    RARITIES = ["Abundant", "Common", "Uncommon", "Rare", "VeryRare", "ExtremelyRare"]
    DEFAULT_COLUMN_WIDTHS = [400, 200]
    DEFAULT_FILE_FILTER = "JSON Files (*.json);;All Files (*)"

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Node Tree Editor")
        self.setGeometry(100, 100, 800, 600)
        self.current_file = None
        self.last_folder = ""

        self._initialize_ui()
        self._load_settings()
        self._apply_stylesheet()

    def _show_error_message(self, title, message):
        """Helper method for consistent error display"""
        print(f"{title}: {message}")
        QMessageBox.critical(self, title, message)

    def _initialize_ui(self):
        """Initialize UI components"""
        self.tree_widget = QTreeWidget()
        self.tree_widget.setHeaderLabels(["Item", "Post Spawn Action"])
        self.tree_widget.setColumnCount(2)
        self.tree_widget.setHeaderHidden(False)
        self.tree_widget.setAlternatingRowColors(True)

        self.tree_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.tree_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree_widget.customContextMenuRequested.connect(self._show_context_menu)

        layout = QVBoxLayout()
        layout.addWidget(self.tree_widget)
        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        self._create_menu_actions()

    def _apply_stylesheet(self):
        """Apply stylesheet from style.css if it exists, otherwise use defaults"""
        try:
            if os.path.exists("style.css"):
                with open("style.css", 'r') as f:
                    self.setStyleSheet(f.read())
        except Exception as e:
            self._show_error_message("Stylesheet Error", f"Error applying stylesheet: {e}")

    def _load_settings(self):
        """Load settings from settings.json"""
        try:
            if os.path.exists("settings.json"):
                with open("settings.json", 'r') as f:
                    settings = json.load(f)

                if 'geometry' in settings:
                    self.restoreGeometry(bytes.fromhex(settings['geometry']))

                if 'last_folder' in settings:
                    self.last_folder = settings['last_folder']

                if 'column_widths' in settings:
                    for i, width in enumerate(settings['column_widths']):
                        if i < self.tree_widget.columnCount():
                            self.tree_widget.setColumnWidth(i, width)
                else:
                    # Set default widths if not saved
                    for i, width in enumerate(self.DEFAULT_COLUMN_WIDTHS):
                        self.tree_widget.setColumnWidth(i, width)

        except Exception as e:
            self._show_error_message("Settings Error", f"Failed to load settings: {e}")

    def _save_settings(self):
        """Save settings to settings.json"""
        settings = {
            'geometry': bytes(self.saveGeometry()).hex(),
            'last_folder': self.last_folder,
            'column_widths': [self.tree_widget.columnWidth(i) for i in range(self.tree_widget.columnCount())]
        }

        try:
            with open("settings.json", 'w', newline='') as f:
                json.dump(settings, f, indent=4)
        except Exception as e:
            self._show_error_message("Settings Error", f"Failed to save settings: {e}")

    def _load_json_file(self):
        """Load JSON file into the tree widget"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Open JSON File", self.last_folder, self.DEFAULT_FILE_FILTER
        )

        if not file_path:
            return

        try:
            with open(file_path, 'r') as f:
                data = json.load(f)

            self.tree_widget.clear()
            self._populate_tree(data)
            self.current_file = file_path
            self.setWindowTitle(f"Node Tree Editor - {file_path}")
            self.last_folder = os.path.dirname(file_path)

        except Exception as e:
            self._show_error_message("File Load Error", f"Failed to load JSON file: {e}")

    def _save_json_file(self):
        """Save current JSON data to file"""
        if not self.current_file:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Save JSON File", self.last_folder, self.DEFAULT_FILE_FILTER
            )
            if not file_path:
                return
        else:
            file_path = self.current_file

        try:
            data = self._collect_tree_data()
            with open(file_path, 'w', newline='') as f:
                json.dump(data, f, indent=4)

            self.current_file = file_path
            self.last_folder = os.path.dirname(file_path)
            QMessageBox.information(self, "Success", "JSON file saved successfully.")

        except Exception as e:
            self._show_error_message("File Save Error", f"Failed to save JSON file: {e}")

    def _populate_tree(self, data, parent=None):
        """Populate tree widget with data recursively"""
        if parent is None:
            parent = self.tree_widget

        if isinstance(data, dict):
            name = data.get("Name", "Root")
            rarity = data.get("Rarity", "")
            actions = data.get("PostSpawnActions", [])
            post_spawn_action = "\n".join(actions) if isinstance(actions, list) else ""
            display_action = post_spawn_action.replace('\r\n', '\n')

            display_text = f"{name} ({rarity})" if rarity else name
            item = QTreeWidgetItem(parent)
            item.setText(self.NAME_COLUMN, display_text)
            item.setText(self.ACTION_COLUMN, display_action)
            item.setData(self.NAME_COLUMN, Qt.UserRole, data)

            if "Children" in data:
                for child in data["Children"]:
                    self._populate_tree(child, item)

        elif isinstance(data, list):
            for item_data in data:
                self._populate_tree(item_data, parent)

    def _collect_tree_data(self):
        """Collect data from tree widget to reconstruct JSON"""
        root_item = self.tree_widget.invisibleRootItem()
        return self._collect_item_data(root_item)

    def _collect_item_data(self, item):
        """Collect data from a single item and its children"""
        data = []

        for i in range(item.childCount()):
            child = item.child(i)
            text = child.text(self.NAME_COLUMN)
            name = text.split(' (')[0]
            rarity = text.split(' (')[1].rstrip(')') if ' (' in text else ""
            post_spawn_action = child.text(self.ACTION_COLUMN)

            if post_spawn_action.strip():
                if "\n" in post_spawn_action:
                    actions = [a.strip().replace('\n', '\r\n') for a in post_spawn_action.split("\n") if a.strip()]
                else:
                    actions = [post_spawn_action.replace('\n', '\r\n')]
            else:
                actions = []

            child_data = {"Name": name}

            if rarity:
                child_data["Rarity"] = rarity

            if actions:
                child_data["PostSpawnActions"] = actions

            children_data = self._collect_item_data(child)
            if children_data:
                child_data["Children"] = children_data

            data.append(child_data)

        return data

    def _show_context_menu(self, pos):
        """Show context menu with item operations"""
        item = self.tree_widget.itemAt(pos)
        if not item:
            return

        menu = QMenu()
        add_child_action = QAction("Add Child Item", menu)
        add_child_action.triggered.connect(lambda: self._add_child_item(item))
        menu.addAction(add_child_action)

        menu.addSeparator()

        rarity_menu = menu.addMenu("Rarity")
        for rarity in self.RARITIES:
            action = QAction(rarity, rarity_menu)
            action.triggered.connect(lambda checked, r=rarity: self._change_rarity(item, r))
            rarity_menu.addAction(action)

        menu.addSeparator()

        expand_all_action = QAction("Expand All", menu)
        expand_all_action.triggered.connect(lambda: self._expand_all_items(self.tree_widget.invisibleRootItem()))
        menu.addAction(expand_all_action)

        collapse_all_action = QAction("Collapse All", menu)
        collapse_all_action.triggered.connect(lambda: self._collapse_all_items(self.tree_widget.invisibleRootItem()))
        menu.addAction(collapse_all_action)

        menu.addSeparator()

        delete_action = QAction("Delete", menu)
        delete_action.triggered.connect(lambda: self._delete_item(item))
        menu.addAction(delete_action)

        menu.exec_(self.tree_widget.viewport().mapToGlobal(pos))

    def _expand_all_items(self, item):
        """Recursively expand all items"""
        if item is None:
            return

        for i in range(item.childCount()):
            child = item.child(i)
            child.setExpanded(True)
            self._expand_all_items(child)

    def _collapse_all_items(self, item):
        """Recursively collapse all items"""
        if item is None:
            return

        for i in range(item.childCount()):
            child = item.child(i)
            child.setExpanded(False)
            self._collapse_all_items(child)

    def _load_parameters(self):
        """Load parameters from parameters.json"""
        parameters = []
        try:
            with open("parameters.json", 'r') as f:
                data = json.load(f)
                parameters = [param["Id"] for param in data.get("Parameters", [])]
        except Exception as e:
            self._show_error_message("Parameters Error", f"Error loading parameters: {e}")
        return parameters

    def _add_child_item(self, parent_item):
        """Add a new child item to the selected parent item"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Add Child Item")
        layout = QFormLayout(dialog)

        # Load parameters from parameters.json
        parameters = self._load_parameters()

        # Name field with autocomplete
        name_edit = QLineEdit(dialog)
        name_edit.setPlaceholderText("Enter name...")
        name_completer = QCompleter(parameters)
        name_completer.setCaseSensitivity(Qt.CaseInsensitive)
        name_completer.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        name_edit.setCompleter(name_completer)

        name_popup = QListView()
        name_popup.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        name_popup.setWordWrap(False)
        name_popup.setMinimumWidth(300)
        name_completer.setPopup(name_popup)

        delegate = CompleterDelegate()
        name_popup.setItemDelegate(delegate)

        layout.addRow("Name:", name_edit)

        # Rarity field with autocomplete
        rarity_edit = QLineEdit(dialog)
        rarity_edit.setPlaceholderText("Enter rarity...")
        rarity_completer = QCompleter(self.RARITIES)
        rarity_completer.setCaseSensitivity(Qt.CaseInsensitive)
        rarity_completer.setCompletionMode(QCompleter.UnfilteredPopupCompletion)
        rarity_edit.setCompleter(rarity_completer)

        rarity_popup = QListView()
        rarity_popup.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        rarity_popup.setWordWrap(False)
        rarity_popup.setMinimumWidth(300)
        rarity_completer.setPopup(rarity_popup)

        rarity_delegate = CompleterDelegate()
        rarity_popup.setItemDelegate(rarity_delegate)

        layout.addRow("Rarity:", rarity_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel,
            Qt.Horizontal, dialog)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)

        if dialog.exec_() == QDialog.Accepted:
            name = name_edit.text().strip()
            rarity = rarity_edit.text().strip()

            if not name:
                QMessageBox.warning(self, "Invalid Input", "Name cannot be empty!")
                return

            # Create new child item
            child_data = {"Name": name}
            if rarity:
                child_data["Rarity"] = rarity

            # Add to tree
            display_text = f"{name} ({rarity})" if rarity else name
            child_item = QTreeWidgetItem(parent_item)
            child_item.setText(self.NAME_COLUMN, display_text)
            child_item.setText(self.ACTION_COLUMN, "")  # Empty Post Spawn Action by default
            child_item.setData(self.NAME_COLUMN, Qt.UserRole, child_data)

            # Expand the parent to show the new child
            parent_item.setExpanded(True)

    def _delete_item(self, item):
        """Delete the selected item from the tree"""
        parent = item.parent()
        if parent:
            parent.removeChild(item)
        else:
            QMessageBox.information(self, "Cannot Delete", "Top-level items cannot be deleted.")

    def _change_rarity(self, item, rarity):
        """Change the rarity of the selected item"""
        name = item.text(self.NAME_COLUMN).split(' (')[0]
        item.setText(self.NAME_COLUMN, f"{name} ({rarity})")

        data = item.data(self.NAME_COLUMN, Qt.UserRole)
        if data:
            data["Rarity"] = rarity
            item.setData(self.NAME_COLUMN, Qt.UserRole, data)

    def _on_item_double_clicked(self, item, column):
        """Handle double click on items"""
        if column == self.NAME_COLUMN:  # Only name column is clickable
            data = item.data(self.NAME_COLUMN, Qt.UserRole)
            if data:
                item.setExpanded(not item.isExpanded())
        elif column == self.ACTION_COLUMN:  # Post spawn action column
            current_action = item.text(self.ACTION_COLUMN)
            text, ok = QInputDialog.getText(
                self,
                "Edit Post Spawn Action",
                "Enter post spawn action:",
                text=current_action
            )

            if ok and text:
                item.setText(self.ACTION_COLUMN, text)

                data = item.data(self.NAME_COLUMN, Qt.UserRole)
                if data:
                    data["PostSpawnActions"] = [text.replace('\n', '\r\n')] if text else []
                    item.setData(self.NAME_COLUMN, Qt.UserRole, data)

    def _create_menu_actions(self):
        """Create menu bar actions"""
        file_menu = self.menuBar().addMenu("File")

        open_action = file_menu.addAction("Open JSON File")
        open_action.triggered.connect(self._load_json_file)

        save_action = file_menu.addAction("Save JSON File")
        save_action.triggered.connect(self._save_json_file)

        exit_action = file_menu.addAction("Exit")
        exit_action.triggered.connect(self.close)

    def closeEvent(self, event):
        """Save settings before closing"""
        self._save_settings()
        event.accept()

if __name__ == "__main__":
    app = QApplication([])
    viewer = JsonTreeViewer()
    viewer.show()
    app.exec_()

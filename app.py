import os
import json
import shutil
import sys
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QMessageBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QFileDialog,
    QComboBox,
    QPlainTextEdit,
    QLabel,
)
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt

import api_client as api

# =========================
#  Configuración de listas
# =========================

UI_DIR = Path(__file__).resolve().parent
LISTS_FILE = UI_DIR / "lists.json"


def load_lists_from_file():
    """Carga categorías, unidades y vendors desde lists.json o crea uno con valores por defecto."""
    if LISTS_FILE.exists():
        try:
            with LISTS_FILE.open("r", encoding="utf-8") as f:
                data = json.load(f)
            categories = data.get("categories", [])
            units = data.get("units", [])
            vendors = data.get("vendors", [])
            return categories, units, vendors
        except Exception:
            pass  # si falla, usamos defaults

    # Defaults (primer arranque)
    default_categories = [
        "Plans & Permits",
        "Preparation",
        "Underground",
        "Trash",
        "Rough Structure",
        "Waterproofing",
        "Rough Framing",
        "Insulation",
        "Drywall",
        "Drywall Texture",
        "Interior Trim",
        "Exterior Finishes",
        "Exterior Structures",
        "HVAC",
        "Roof",
        "Solar Panels",
        "Rough Plumbing",
        "Rough Electrical",
        "Windows",
        "Doors",
        "Flooring",
        "Stair Case",
        "Ceramic Tile",
        "Cabinets",
        "Countertops",
        "Paint",
        "Appliances",
        "Finish Plumbing",
        "Finish Electrical",
        "Landscaping",
        "Clean-up",
        "Manufactured Units Assembler",
        "Profit & Overhead",
    ]
    default_units = ["Each", "SF", "LF", "SY", "CY", "HR", "DAY", "LS"]
    default_vendors = []

    save_lists_to_file(default_categories, default_units, default_vendors)
    return default_categories, default_units, default_vendors


def save_lists_to_file(categories, units, vendors):
    data = {
        "categories": categories,
        "units": units,
        "vendors": vendors,
    }
    with LISTS_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# =========================
#  Diálogo para editar listas
# =========================


class ManageListDialog(QDialog):
    """Editor simple de lista: un ítem por línea, sin duplicados."""

    def __init__(self, title: str, items: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)

        layout = QVBoxLayout(self)

        self.text = QPlainTextEdit()
        self.text.setPlainText("\n".join(items))
        layout.addWidget(self.text)

        buttons_layout = QHBoxLayout()
        layout.addLayout(buttons_layout)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons_layout.addWidget(btn_cancel)

        btn_save = QPushButton("Save")
        btn_save.clicked.connect(self.accept)
        buttons_layout.addWidget(btn_save)

    def get_items(self) -> list[str]:
        raw = self.text.toPlainText().splitlines()
        items: list[str] = []
        for line in raw:
            s = line.strip()
            if s and s not in items:
                items.append(s)
        return items


# =========================
#  Diálogo de edición/creación
# =========================


class EditDialog(QDialog):
    """
    Diálogo para crear/editar un material.
    - Image → QLineEdit + botón Browse
    - Unit → QComboBox con unit_options
    - Item Category → QComboBox con category_options
    - Vendor → QComboBox con vendor_options

    Incluye validación:
    - Item Category no puede ser vacío
    - Price debe ser número
    - Unit debe ser de la lista
    """

    def __init__(self, data: dict, category_options, unit_options, vendor_options, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Material editor")
        self.data = data
        self.category_options = category_options
        self.unit_options = unit_options
        self.vendor_options = vendor_options
        self.inputs: dict[str, QWidget] = {}

        layout = QVBoxLayout(self)

        form = QFormLayout()
        layout.addLayout(form)

        for key, value in data.items():
            norm_key = key.replace(" ", "").strip().lower()

            # 🔹 Campo especial: Image → QLineEdit + Browse
            if norm_key == "image":
                row_widget = QWidget()
                h_layout = QHBoxLayout(row_widget)
                h_layout.setContentsMargins(0, 0, 0, 0)

                line = QLineEdit(str(value))
                self.inputs[key] = line

                btn_browse = QPushButton("Browse...")
                btn_browse.clicked.connect(lambda _, ln=line: self._choose_image(ln))

                h_layout.addWidget(line)
                h_layout.addWidget(btn_browse)

                form.addRow(key + ":", row_widget)

            # 🔹 Unit → dropdown
            elif norm_key == "unit":
                combo = QComboBox()
                combo.addItems(self.unit_options)

                current = str(value).strip()
                if current:
                    if current not in self.unit_options:
                        combo.insertItem(0, current)
                    idx = combo.findText(current)
                    if idx >= 0:
                        combo.setCurrentIndex(idx)

                self.inputs[key] = combo
                form.addRow(key + ":", combo)

            # 🔹 Item Category → dropdown
            elif norm_key == "itemcategory":
                combo = QComboBox()
                combo.addItems(self.category_options)

                current = str(value).strip()
                if current:
                    if current not in self.category_options:
                        combo.insertItem(0, current)
                    idx = combo.findText(current)
                    if idx >= 0:
                        combo.setCurrentIndex(idx)

                self.inputs[key] = combo
                form.addRow(key + ":", combo)

            # 🔹 Vendor → dropdown
            elif norm_key == "vendor":
                combo = QComboBox()
                combo.addItems(self.vendor_options)

                current = str(value).strip()
                if current:
                    if current not in self.vendor_options:
                        combo.insertItem(0, current)
                    idx = combo.findText(current)
                    if idx >= 0:
                        combo.setCurrentIndex(idx)

                self.inputs[key] = combo
                form.addRow(key + ":", combo)

            # 🔹 Todo lo demás → QLineEdit
            else:
                line = QLineEdit(str(value))
                self.inputs[key] = line
                form.addRow(key + ":", line)

        # Botones
        buttons_layout = QHBoxLayout()
        layout.addLayout(buttons_layout)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        buttons_layout.addWidget(btn_cancel)

        btn_save = QPushButton("Save")
        btn_save.clicked.connect(self.accept)
        buttons_layout.addWidget(btn_save)

    def _choose_image(self, line_edit: QLineEdit):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select image",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp);;All files (*.*)",
        )
        if file_path:
            line_edit.setText(file_path)

    def get_data(self) -> dict:
        """Devuelve un dict con los valores editados (sin validar)."""
        new_data = {}
        for key, widget in self.inputs.items():
            if isinstance(widget, QLineEdit):
                new_data[key] = widget.text()
            elif isinstance(widget, QComboBox):
                new_data[key] = widget.currentText()
            else:
                new_data[key] = ""
        return new_data

    def accept(self):
        """Validación antes de cerrar como aceptado."""
        data = self.get_data()

        errors = []

        # Item Category obligatorio
        cat = (data.get("Item Category") or "").strip()
        if not cat:
            errors.append("Item Category is required.")

        # Price numérico
        price_str = (data.get("Price") or "").strip()
        if price_str:
            try:
                float(price_str)
            except ValueError:
                errors.append("Price must be a valid number.")
        else:
            errors.append("Price is required.")

        # Unit debe ser de la lista
        unit = (data.get("Unit") or "").strip()
        if not unit:
            errors.append("Unit is required.")
        elif unit not in self.unit_options:
            errors.append("Unit must be one of the predefined units.")

        if errors:
            QMessageBox.warning(self, "Validation error", "\n".join(errors))
            return

        super().accept()


# =========================
#  Ventana principal
# =========================


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NGM Data Base UI")

        # Cargar listas dinámicas
        categories, units, vendors = load_lists_from_file()
        self.category_options = categories
        self.unit_options = units
        self.vendor_options = vendors

        # Cache de materiales para búsqueda
        self.all_materials: list[dict] = []

        # Widget central
        central = QWidget()
        self.setCentralWidget(central)

        # Layout raíz horizontal: izquierda (tabla) / derecha (preview img)
        root_layout = QHBoxLayout()
        central.setLayout(root_layout)

        # ----- Panel izquierdo -----
        left_layout = QVBoxLayout()
        root_layout.addLayout(left_layout, stretch=3)

        # Barra de búsqueda
        search_layout = QHBoxLayout()
        left_layout.addLayout(search_layout)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by ID, Short Description, Category or Vendor...")
        self.search_input.textChanged.connect(self.apply_filter)
        search_layout.addWidget(self.search_input)

        # Tabla
        self.table = QTableWidget()
        self.table.itemSelectionChanged.connect(self.update_image_preview)
        left_layout.addWidget(self.table)

        # Layout horizontal para botones (CRUD)
        buttons_layout = QHBoxLayout()
        left_layout.addLayout(buttons_layout)

        self.btn_reload = QPushButton("Reload materials")
        self.btn_reload.clicked.connect(self.load_materials)
        buttons_layout.addWidget(self.btn_reload)

        self.btn_add = QPushButton("Add new")
        self.btn_add.clicked.connect(self.add_new)
        buttons_layout.addWidget(self.btn_add)

        self.btn_edit = QPushButton("Edit selected")
        self.btn_edit.clicked.connect(self.edit_selected)
        buttons_layout.addWidget(self.btn_edit)

        self.btn_delete = QPushButton("Delete selected")
        self.btn_delete.clicked.connect(self.delete_selected)
        buttons_layout.addWidget(self.btn_delete)

        buttons_layout.addStretch()

        # Layout para botones de listas
        lists_layout = QHBoxLayout()
        left_layout.addLayout(lists_layout)

        self.btn_manage_categories = QPushButton("Manage categories")
        self.btn_manage_categories.clicked.connect(self.manage_categories)
        lists_layout.addWidget(self.btn_manage_categories)

        self.btn_manage_units = QPushButton("Manage units")
        self.btn_manage_units.clicked.connect(self.manage_units)
        lists_layout.addWidget(self.btn_manage_units)

        self.btn_manage_vendors = QPushButton("Manage vendors")
        self.btn_manage_vendors.clicked.connect(self.manage_vendors)
        lists_layout.addWidget(self.btn_manage_vendors)

        lists_layout.addStretch()

        # ----- Panel derecho: preview de imagen -----
        right_layout = QVBoxLayout()
        root_layout.addLayout(right_layout, stretch=1)

        self.image_label = QLabel("No image")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumSize(200, 200)
        self.image_label.setStyleSheet("border: 1px solid #ccc;")
        right_layout.addWidget(self.image_label)

        # Espaciador
        right_layout.addStretch()

        # Cargar datos al inicio
        self.load_materials()

    # ======== Helpers de tabla y datos ========

    def load_materials(self):
        """Carga los materiales desde el API y repuebla la tabla (reset de búsqueda)."""
        try:
            materials = api.get_materials()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error loading materials:\n{e}")
            return

        self.all_materials = materials or []
        self.search_input.setText("")  # limpia filtro
        self._populate_table(self.all_materials)

    def _populate_table(self, materials: list[dict]):
        """Rellena la tabla con la lista dada de materiales."""
        if not materials:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            self.image_label.setText("No image")
            self.image_label.setPixmap(QPixmap())
            return

        headers = list(materials[0].keys())
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(materials))

        for row_idx, row_data in enumerate(materials):
            for col_idx, key in enumerate(headers):
                value = row_data.get(key, "")
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() ^ Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(row_idx, col_idx, item)

        # Ajustar tamaños de columnas:
        # - Descripciones con ancho controlado
        # - Otras por contenido
        for col_idx, key in enumerate(headers):
            if key in ("Short Description", "Full Description"):
                self.table.setColumnWidth(col_idx, 250)
            else:
                self.table.resizeColumnToContents(col_idx)

        # Reset preview porque la selección cambia
        self.update_image_preview()

    def apply_filter(self, text: str):
        """Filtra la tabla según el texto de búsqueda."""
        text = (text or "").strip().lower()
        if not text:
            self._populate_table(self.all_materials)
            return

        def matches(row: dict) -> bool:
            for key in ("ID", "Short Description", "Item Category", "Vendor"):
                val = str(row.get(key, "")).lower()
                if text in val:
                    return True
            return False

        filtered = [r for r in self.all_materials if matches(r)]
        self._populate_table(filtered)

    def get_selected_row_index(self) -> int | None:
        selected_items = self.table.selectedItems()
        if not selected_items:
            return None
        return selected_items[0].row()

    def get_headers(self) -> list[str]:
        headers = []
        for col in range(self.table.columnCount()):
            item = self.table.horizontalHeaderItem(col)
            headers.append(item.text() if item else "")
        return headers

    def get_selected_id(self) -> str | None:
        row = self.get_selected_row_index()
        if row is None:
            return None

        id_col = None
        for col in range(self.table.columnCount()):
            header = self.table.horizontalHeaderItem(col).text()
            if header == "ID":
                id_col = col
                break

        if id_col is None:
            return None

        id_item = self.table.item(row, id_col)
        if id_item is None:
            return None

        item_id = id_item.text().strip()
        return item_id or None

    # ======== Preview de imagen ========

    def update_image_preview(self):
        """Actualiza el preview de la imagen según la fila seleccionada."""
        row = self.get_selected_row_index()
        if row is None:
            self.image_label.setText("No image")
            self.image_label.setPixmap(QPixmap())
            return

        # Buscar columna Image
        image_col = None
        for col in range(self.table.columnCount()):
            header = self.table.horizontalHeaderItem(col).text()
            if header == "Image":
                image_col = col
                break

        if image_col is None:
            self.image_label.setText("No image")
            self.image_label.setPixmap(QPixmap())
            return

        item = self.table.item(row, image_col)
        rel_path = item.text().strip() if item else ""
        if not rel_path:
            self.image_label.setText("No image")
            self.image_label.setPixmap(QPixmap())
            return

        # Construir ruta absoluta al backend (NGM HUB)
        ui_dir = Path(__file__).resolve().parent
        desktop_dir = ui_dir.parent
        backend_root = desktop_dir / "NGM HUB"

        full_path = backend_root / rel_path  # rel_path ya incluye "images/..."

        if not full_path.is_file():
            self.image_label.setText("Image not found")
            self.image_label.setPixmap(QPixmap())
            return

        pix = QPixmap(str(full_path))
        if pix.isNull():
            self.image_label.setText("Image error")
            self.image_label.setPixmap(QPixmap())
            return

        # Escalar manteniendo proporción al tamaño disponible
        pix_scaled = pix.scaled(
            self.image_label.width(),
            self.image_label.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.setPixmap(pix_scaled)
        self.image_label.setText("")

    # ======== Manejo de imágenes (servidor) ========

    def process_image_for_material(self, data: dict) -> dict:
        """
        Si Image apunta a un archivo real, copia la imagen a NGM HUB/images/<Category>/
        y cambia Image a una ruta relativa tipo 'images/Waterproofing/M001.jpg'.
        """
        raw_path = (data.get("Image") or "").strip()
        if not raw_path or not os.path.isfile(raw_path):
            return data

        item_id = (data.get("ID") or "").strip()
        if not item_id:
            return data

        category = (data.get("Item Category") or "").strip() or "Uncategorized"
        # Sanitizar un poco el nombre de carpeta
        safe_cat = category.replace("/", "-").replace("\\", "-")

        ui_dir = Path(__file__).resolve().parent
        desktop_dir = ui_dir.parent
        backend_root = desktop_dir / "NGM HUB"
        backend_images_dir = backend_root / "images" / safe_cat

        backend_images_dir.mkdir(parents=True, exist_ok=True)

        src = Path(raw_path)
        ext = src.suffix or ".jpg"
        dest = backend_images_dir / f"{item_id}{ext}"

        try:
            shutil.copy2(src, dest)
        except Exception as e:
            QMessageBox.warning(self, "Image copy error", f"Could not copy image:\n{e}")
            return data

        data["Image"] = f"images/{safe_cat}/{item_id}{ext}"
        return data

    # ======== Acciones CRUD ========

    def delete_selected(self):
        item_id = self.get_selected_id()
        if not item_id:
            QMessageBox.warning(self, "No selection", "Please select a row with a valid ID.")
            return

        reply = QMessageBox.question(
            self,
            "Confirm delete",
            f"Are you sure you want to delete item with ID '{item_id}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            api.delete_material(item_id)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error deleting item:\n{e}")
            return

        QMessageBox.information(self, "Deleted", f"Item '{item_id}' deleted successfully.")
        self.load_materials()

    def edit_selected(self):
        row = self.get_selected_row_index()
        if row is None:
            QMessageBox.warning(self, "No selection", "Please select a row to edit.")
            return

        item_id = self.get_selected_id()
        if not item_id:
            QMessageBox.warning(self, "No ID", "Selected row has no valid ID.")
            return

        row_data = {}
        for col in range(self.table.columnCount()):
            header = self.table.horizontalHeaderItem(col).text()
            item = self.table.item(row, col)
            value = item.text() if item is not None else ""
            row_data[header] = value

        dlg = EditDialog(
            row_data,
            category_options=self.category_options,
            unit_options=self.unit_options,
            vendor_options=self.vendor_options,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_data = dlg.get_data()

        if "ID" in new_data:
            new_data["ID"] = item_id

        new_data = self.process_image_for_material(new_data)

        updates = {k: v for k, v in new_data.items() if k != "ID"}

        try:
            api.update_material(item_id, updates)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error updating item:\n{e}")
            return

        QMessageBox.information(self, "Updated", f"Item '{item_id}' updated successfully.")
        self.load_materials()

    def add_new(self):
        if self.table.columnCount() == 0:
            QMessageBox.warning(self, "No headers", "There are no columns in the table.")
            return

        headers = self.get_headers()
        initial_data = {h: "" for h in headers}

        dlg = EditDialog(
            initial_data,
            category_options=self.category_options,
            unit_options=self.unit_options,
            vendor_options=self.vendor_options,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        new_data = dlg.get_data()

        item_id = (new_data.get("ID") or "").strip()
        if not item_id:
            QMessageBox.warning(self, "Missing ID", "Field 'ID' is required.")
            return

        new_data = self.process_image_for_material(new_data)

        try:
            api.create_material(new_data)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error creating item:\n{e}")
            return

        QMessageBox.information(self, "Created", f"Item '{item_id}' created successfully.")
        self.load_materials()

    # ======== Gestión de listas (categorías, unidades, vendors) ========

    def manage_categories(self):
        dlg = ManageListDialog("Manage Categories", self.category_options, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.category_options = dlg.get_items()
        save_lists_to_file(self.category_options, self.unit_options, self.vendor_options)

    def manage_units(self):
        dlg = ManageListDialog("Manage Units", self.unit_options, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.unit_options = dlg.get_items()
        save_lists_to_file(self.category_options, self.unit_options, self.vendor_options)

    def manage_vendors(self):
        dlg = ManageListDialog("Manage Vendors", self.vendor_options, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.vendor_options = dlg.get_items()
        save_lists_to_file(self.category_options, self.unit_options, self.vendor_options)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.resize(1400, 700)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

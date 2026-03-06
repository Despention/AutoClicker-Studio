"""
steps_editor.py — QTableWidget-based editor for macro steps.

Supports: inline double-click editing, drag-and-drop row reorder,
          move up/down, add, delete, duplicate.
"""
from typing import List

from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont

STEP_TYPES = ["click", "move", "type", "key", "scroll", "hotkey"]
COLUMNS = ["#", "Тип", "Параметры", "Задержка (с)", "Якорь"]


# ---------------------------------------------------------------------------
# Step edit dialog
# ---------------------------------------------------------------------------

class StepEditDialog(QDialog):
    """Modal dialog for editing a single step."""

    def __init__(self, step: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Редактировать шаг")
        self.setMinimumWidth(420)
        self._step = dict(step)  # local mutable copy
        self._param_fields: dict = {}
        self._build_ui()

    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QFormLayout(self)
        layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        # Type selector
        self._type_combo = QComboBox()
        self._type_combo.addItems(STEP_TYPES)
        self._type_combo.setCurrentText(self._step.get("type", "click"))
        layout.addRow("Тип события:", self._type_combo)

        # Delay
        self._delay_spin = QDoubleSpinBox()
        self._delay_spin.setRange(0.0, 3600.0)
        self._delay_spin.setSingleStep(0.1)
        self._delay_spin.setDecimals(3)
        self._delay_spin.setSuffix(" с")
        self._delay_spin.setValue(float(self._step.get("delay", 0.0)))
        layout.addRow("Задержка перед шагом:", self._delay_spin)

        # Dynamic parameter area
        self._params_group = QGroupBox("Параметры")
        self._params_layout = QFormLayout(self._params_group)
        layout.addRow(self._params_group)

        # Populate params for current type
        self._refresh_params(self._type_combo.currentText())

        # Connect type change AFTER initial populate
        self._type_combo.currentTextChanged.connect(self._refresh_params)

        # OK / Cancel
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def _clear_params(self) -> None:
        while self._params_layout.rowCount():
            self._params_layout.removeRow(0)
        self._param_fields.clear()

    def _add_field(self, label: str, key: str, default: str = "") -> None:
        edit = QLineEdit(str(default))
        self._params_layout.addRow(label + ":", edit)
        self._param_fields[key] = edit

    def _refresh_params(self, step_type: str) -> None:
        self._clear_params()
        s = self._step  # shorthand

        if step_type in ("click", "move"):
            self._add_field("X (пиксели)", "x", s.get("x", 0))
            self._add_field("Y (пиксели)", "y", s.get("y", 0))
            if step_type == "click":
                self._add_field(
                    "Кнопка  (left / right / middle)",
                    "button",
                    s.get("button", "left"),
                )
        elif step_type == "type":
            self._add_field("Текст для ввода", "text", s.get("text", ""))
        elif step_type == "key":
            self._add_field(
                "Клавиша  (enter / f5 / ctrl / …)",
                "key",
                s.get("key", ""),
            )
        elif step_type == "scroll":
            self._add_field("X", "x", s.get("x", 0))
            self._add_field("Y", "y", s.get("y", 0))
            self._add_field("DY  (+ вверх / − вниз)", "dy", s.get("dy", 0))
        elif step_type == "hotkey":
            keys = s.get("keys", [])
            self._add_field(
                "Клавиши через '+'  (ctrl+c)",
                "keys_str",
                "+".join(keys) if isinstance(keys, list) else str(keys),
            )

    def get_step(self) -> dict:
        t = self._type_combo.currentText()
        result: dict = {"type": t, "delay": self._delay_spin.value()}

        # Preserve anchor_path
        if self._step.get("anchor_path"):
            result["anchor_path"] = self._step["anchor_path"]

        for key, edit in self._param_fields.items():
            raw = edit.text().strip()
            if key in ("x", "y", "dy"):
                try:
                    result[key] = int(raw)
                except ValueError:
                    result[key] = 0
            elif key == "keys_str":
                result["keys"] = [k.strip() for k in raw.split("+") if k.strip()]
            else:
                result[key] = raw

        return result


# ---------------------------------------------------------------------------
# Steps editor widget
# ---------------------------------------------------------------------------

class StepsEditor(QWidget):
    """Full-featured step list editor with table, toolbar, and drag-drop."""

    steps_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._steps: List[dict] = []
        self._highlighted_row: int = -1
        self._build_ui()

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Toolbar row
        toolbar = QHBoxLayout()
        toolbar.setSpacing(4)
        self._btn_up        = self._make_btn("↑", "#edf2f7", "#cbd5e0", "Переместить вверх",   self._move_up)
        self._btn_down      = self._make_btn("↓", "#edf2f7", "#cbd5e0", "Переместить вниз",   self._move_down)
        self._btn_add       = self._make_btn("+ Добавить",  "#c6f6d5", "#9ae6b4", "Добавить новый шаг",    self._add_step)
        self._btn_delete    = self._make_btn("🗑 Удалить",  "#fed7d7", "#feb2b2", "Удалить шаг",          self._delete_step)
        self._btn_duplicate = self._make_btn("⎎ Дублировать", "#bee3f8", "#90cdf4", "Дублировать шаг", self._duplicate_step)
        for btn in (
            self._btn_up, self._btn_down, self._btn_add,
            self._btn_delete, self._btn_duplicate,
        ):
            toolbar.addWidget(btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Table
        self._table = QTableWidget(0, len(COLUMNS))
        self._table.setHorizontalHeaderLabels(COLUMNS)
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self._table.setDragEnabled(True)
        self._table.setAcceptDrops(True)
        self._table.setDropIndicatorShown(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setDefaultSectionSize(34)
        self._table.doubleClicked.connect(self._on_double_click)
        self._table.model().rowsMoved.connect(self._on_rows_moved)

        layout.addWidget(self._table)

    @staticmethod
    def _make_btn(text: str, bg: str, hover: str, tip: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedHeight(30)
        btn.setToolTip(tip)
        btn.setStyleSheet(
            f"QPushButton {{ background-color:{bg}; border:1px solid #cbd5e0;"
            f"border-radius:6px; padding:2px 10px; font-size:12px; color:#2d3748; }}"
            f"QPushButton:hover {{ background-color:{hover}; }}"
        )
        btn.clicked.connect(slot)
        return btn

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_steps(self, steps: List[dict]) -> None:
        self._steps = [dict(s) for s in steps]
        self._highlighted_row = -1
        self._refresh_table()

    def get_steps(self) -> List[dict]:
        return [dict(s) for s in self._steps]

    def highlight_row(self, row: int) -> None:
        """Highlight the currently-playing row (called from playback)."""
        # Clear previous highlight
        if 0 <= self._highlighted_row < self._table.rowCount():
            self._color_row(self._highlighted_row, None)
        self._highlighted_row = row
        if 0 <= row < self._table.rowCount():
            self._color_row(row, QColor("#c8f7c5"))
            self._table.scrollToItem(self._table.item(row, 0))

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _color_row(self, row: int, color) -> None:
        for col in range(self._table.columnCount()):
            item = self._table.item(row, col)
            if item:
                if color:
                    item.setBackground(color)
                else:
                    item.setData(Qt.ItemDataRole.BackgroundRole, None)

    def _refresh_table(self) -> None:
        self._table.setRowCount(0)
        for i, step in enumerate(self._steps):
            self._table.insertRow(i)
            self._populate_row(i, step)

    # Colours for each step type
    _TYPE_COLORS = {
        "click":  ("#3182ce", "#ebf8ff"),   # blue
        "move":   ("#805ad5", "#faf5ff"),   # purple
        "type":   ("#38a169", "#f0fff4"),   # green
        "key":    ("#d69e2e", "#fffff0"),   # yellow
        "scroll": ("#e53e3e", "#fff5f5"),   # red
        "hotkey": ("#dd6b20", "#fffaf0"),   # orange
    }

    def _populate_row(self, row: int, step: dict) -> None:
        t     = step.get("type", "")
        delay = float(step.get("delay", 0.0))
        anchor = "✓" if step.get("anchor_path") else ""

        cells = [str(row + 1), t, self._format_params(step), f"{delay:.3f}", anchor]
        fg, bg = self._TYPE_COLORS.get(t, ("#2d3748", "#ffffff"))
        for col, text in enumerate(cells):
            item = QTableWidgetItem(text)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if col == 1:   # Type cell — coloured badge
                item.setForeground(QColor(fg))
                item.setBackground(QColor(bg))
            self._table.setItem(row, col, item)

    def _format_params(self, step: dict) -> str:
        t = step.get("type", "")
        if t in ("click", "move"):
            base = f"x={step.get('x', 0)}, y={step.get('y', 0)}"
            return base + (f", btn={step.get('button', 'left')}" if t == "click" else "")
        if t == "type":
            text = step.get("text", "")
            return f'"{text[:40]}{"…" if len(text) > 40 else ""}"'
        if t == "key":
            return step.get("key", "")
        if t == "scroll":
            return f"x={step.get('x', 0)}, y={step.get('y', 0)}, dy={step.get('dy', 0)}"
        if t == "hotkey":
            return "+".join(step.get("keys", []))
        return ""

    def _current_row(self) -> int:
        return self._table.currentRow()

    # ------------------------------------------------------------------
    # Slot: drag-drop row reorder → sync _steps
    # ------------------------------------------------------------------

    def _on_rows_moved(self, parent, src_start, src_end, dest, dest_row):
        # QTableWidget internal move already updated the visual table;
        # we need to mirror the reorder in self._steps.
        new_steps = []
        for r in range(self._table.rowCount()):
            # Find the matching step by the #-column text (row+1)
            # After a move the table items represent the new visual order;
            # since all items are re-indexed we rebuild from scratch.
            _ = r  # suppress warning
        # Rebuild self._steps from current table visual order
        self._sync_steps_from_table()
        self.steps_changed.emit()

    def _sync_steps_from_table(self) -> None:
        """Rebuild self._steps by reading the table row order."""
        if len(self._steps) != self._table.rowCount():
            return  # Mismatch; skip
        old = list(self._steps)
        # The table's row-move changes the visual rows but *not* the items
        # (they follow the row). Re-number them.
        new: List[dict] = []
        for r in range(self._table.rowCount()):
            # Use the old index stored at original position; not reliable.
            # Fallback: rely on the fact that Qt moves entire rows, so
            # visual order is already correct — just re-number using `old`.
            # Actually after InternalMove the QTableWidgetItems have been
            # shifted, so their content is valid. We read params back
            # from the old list using the type-cell text.
            pass
        # The simplest robust approach: use type+params text to find each step.
        # For simplicity refresh via _refresh_table (which uses self._steps).
        # We only need to re-index rowsMoved to keep _steps in sync.
        # Replace with a concrete implementation:
        visit = set()
        reordered: List[dict] = []
        for r in range(self._table.rowCount()):
            type_text = (self._table.item(r, 1) or QTableWidgetItem("")).text()
            params_text = (self._table.item(r, 2) or QTableWidgetItem("")).text()
            for i, s in enumerate(old):
                if i not in visit and s.get("type") == type_text:
                    fmt = self._format_params(s)
                    if fmt == params_text:
                        reordered.append(s)
                        visit.add(i)
                        break
            else:
                # Could not match — keep original
                if r < len(old):
                    reordered.append(old[r])

        if len(reordered) == len(self._steps):
            self._steps = reordered
            # Re-number # column
            for r in range(self._table.rowCount()):
                item = self._table.item(r, 0)
                if item:
                    item.setText(str(r + 1))

    # ------------------------------------------------------------------
    # Slots: toolbar buttons
    # ------------------------------------------------------------------

    def _on_double_click(self, index):
        row = index.row()
        if not (0 <= row < len(self._steps)):
            return
        dlg = StepEditDialog(self._steps[row], self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._steps[row] = dlg.get_step()
            self._populate_row(row, self._steps[row])
            self.steps_changed.emit()

    def _move_up(self) -> None:
        row = self._current_row()
        if row <= 0:
            return
        self._steps[row], self._steps[row - 1] = self._steps[row - 1], self._steps[row]
        self._refresh_table()
        self._table.selectRow(row - 1)
        self.steps_changed.emit()

    def _move_down(self) -> None:
        row = self._current_row()
        if row < 0 or row >= len(self._steps) - 1:
            return
        self._steps[row], self._steps[row + 1] = self._steps[row + 1], self._steps[row]
        self._refresh_table()
        self._table.selectRow(row + 1)
        self.steps_changed.emit()

    def _add_step(self) -> None:
        template = {"type": "click", "x": 0, "y": 0, "button": "left", "delay": 0.5}
        dlg = StepEditDialog(template, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            row = self._current_row()
            pos = row + 1 if row >= 0 else len(self._steps)
            self._steps.insert(pos, dlg.get_step())
            self._refresh_table()
            self._table.selectRow(pos)
            self.steps_changed.emit()

    def _delete_step(self) -> None:
        row = self._current_row()
        if row < 0:
            return
        self._steps.pop(row)
        self._refresh_table()
        if self._steps:
            self._table.selectRow(min(row, len(self._steps) - 1))
        self.steps_changed.emit()

    def _duplicate_step(self) -> None:
        row = self._current_row()
        if row < 0:
            return
        self._steps.insert(row + 1, dict(self._steps[row]))
        self._refresh_table()
        self._table.selectRow(row + 1)
        self.steps_changed.emit()

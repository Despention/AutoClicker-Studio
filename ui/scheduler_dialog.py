"""
scheduler_dialog.py — Configure schedule and hotkey for a scenario.
"""
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
)
from PyQt6.QtCore import QTime

# --- Constants ---

SCHEDULE_LABELS = [
    "Каждые N минут",
    "Каждый час",
    "Ежедневно в заданное время",
    "По дням недели",
]

SCHEDULE_KEYS = [
    "interval_minutes",
    "hourly",
    "daily",
    "weekly",
]

WEEKDAYS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAYS_RU = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]


class SchedulerDialog(QDialog):
    """Modal dialog for configuring schedule + global hotkey."""

    def __init__(self, scenario_name: str, existing: dict = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Планировщик — {scenario_name}")
        self.setMinimumWidth(400)
        self._result: dict | None = None
        self._build_ui(existing or {})

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_ui(self, existing: dict) -> None:
        layout = QVBoxLayout(self)

        # --- Schedule type ---
        form_top = QFormLayout()
        self._type_combo = QComboBox()
        self._type_combo.addItems(SCHEDULE_LABELS)
        form_top.addRow("Тип расписания:", self._type_combo)
        layout.addLayout(form_top)

        # --- Dynamic params area ---
        self._params_group = QGroupBox("Параметры расписания")
        self._params_layout = QFormLayout(self._params_group)
        layout.addWidget(self._params_group)

        # --- Hotkey ---
        hk_group = QGroupBox("Глобальная горячая клавиша")
        hk_layout = QFormLayout(hk_group)
        self._hk_edit = QLineEdit()
        self._hk_edit.setPlaceholderText("Пример: <ctrl>+<shift>+r")
        hk_layout.addRow("Комбинация:", self._hk_edit)
        hk_layout.addRow(
            QLabel("<small>Используйте формат pynput: &lt;ctrl&gt;+&lt;alt&gt;+r</small>")
        )
        layout.addWidget(hk_group)

        # --- Buttons ---
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        # Restore existing and init params
        self._restore_existing(existing)
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        self._on_type_changed()
        # Re-restore time/value after params widgets are created
        self._restore_params(existing)

    def _clear_params(self) -> None:
        while self._params_layout.rowCount():
            self._params_layout.removeRow(0)

    def _on_type_changed(self) -> None:
        self._clear_params()
        idx = self._type_combo.currentIndex()
        key = SCHEDULE_KEYS[idx]

        if key == "interval_minutes":
            self._spin_minutes = QSpinBox()
            self._spin_minutes.setRange(1, 1440)
            self._spin_minutes.setValue(30)
            self._spin_minutes.setSuffix(" мин")
            self._params_layout.addRow("Интервал:", self._spin_minutes)

        elif key == "hourly":
            self._params_layout.addRow(QLabel("Сценарий будет запускаться каждый час."))

        elif key == "daily":
            self._time_edit = QTimeEdit(QTime(9, 0))
            self._time_edit.setDisplayFormat("HH:mm")
            self._params_layout.addRow("Время запуска:", self._time_edit)

        elif key == "weekly":
            self._day_combo = QComboBox()
            self._day_combo.addItems(WEEKDAYS_RU)
            self._time_edit = QTimeEdit(QTime(9, 0))
            self._time_edit.setDisplayFormat("HH:mm")
            self._params_layout.addRow("День недели:", self._day_combo)
            self._params_layout.addRow("Время запуска:", self._time_edit)

    # ------------------------------------------------------------------
    # Restore existing settings
    # ------------------------------------------------------------------

    def _restore_existing(self, existing: dict) -> None:
        hotkey = existing.get("hotkey") or ""
        self._hk_edit.setText(hotkey)

        stype = existing.get("schedule_type", "")
        if stype in SCHEDULE_KEYS:
            idx = SCHEDULE_KEYS.index(stype)
            self._type_combo.setCurrentIndex(idx)

    def _restore_params(self, existing: dict) -> None:
        stype = existing.get("schedule_type", "")
        svalue = existing.get("schedule_value", "")
        if not stype or not svalue:
            return
        try:
            if stype == "interval_minutes" and hasattr(self, "_spin_minutes"):
                self._spin_minutes.setValue(int(svalue))
            elif stype == "daily" and hasattr(self, "_time_edit"):
                h, m = svalue.split(":")
                self._time_edit.setTime(QTime(int(h), int(m)))
            elif stype == "weekly" and hasattr(self, "_day_combo"):
                day, time_str = svalue.split(",", 1)
                day = day.strip().lower()
                if day in WEEKDAYS_EN:
                    self._day_combo.setCurrentIndex(WEEKDAYS_EN.index(day))
                h, m = time_str.strip().split(":")
                self._time_edit.setTime(QTime(int(h), int(m)))
        except (ValueError, AttributeError):
            pass  # Non-critical; just use defaults

    # ------------------------------------------------------------------
    # Accept
    # ------------------------------------------------------------------

    def _on_accept(self) -> None:
        idx = self._type_combo.currentIndex()
        key = SCHEDULE_KEYS[idx]
        value = ""

        if key == "interval_minutes":
            value = str(self._spin_minutes.value())
        elif key == "hourly":
            value = ""
        elif key == "daily":
            value = self._time_edit.time().toString("HH:mm")
        elif key == "weekly":
            day = WEEKDAYS_EN[self._day_combo.currentIndex()]
            time_str = self._time_edit.time().toString("HH:mm")
            value = f"{day},{time_str}"

        self._result = {
            "schedule_type": key,
            "schedule_value": value,
            "hotkey": self._hk_edit.text().strip(),
        }
        self.accept()

    def get_result(self) -> dict | None:
        return self._result

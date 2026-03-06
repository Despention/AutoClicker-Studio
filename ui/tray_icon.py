"""
tray_icon.py — System-tray icon with contextual menu.
"""
from typing import List

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu
from PyQt6.QtGui import QIcon, QPixmap, QColor, QPainter
from PyQt6.QtCore import Qt, pyqtSignal, QObject


def _build_icon(size: int = 22, color: str = "#2980b9") -> QIcon:
    """Generate a simple circle icon when no .ico file is available."""
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(1, 1, size - 2, size - 2)
    p.end()
    return QIcon(px)


class TrayIcon(QObject):
    """Wraps QSystemTrayIcon and exposes high-level signals."""

    show_window_requested  = pyqtSignal()
    quit_requested         = pyqtSignal()
    run_scenario_requested = pyqtSignal(int)   # scenario_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tray = QSystemTrayIcon(self)
        self._tray.setIcon(_build_icon())
        self._tray.setToolTip("AutoClick Studio")
        self._scenarios: List[dict] = []
        self._build_menu()
        self._tray.activated.connect(self._on_activated)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def show(self) -> None:
        self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def notify(self, title: str, body: str, duration_ms: int = 4000) -> None:
        self._tray.showMessage(
            title, body, QSystemTrayIcon.MessageIcon.Information, duration_ms
        )

    def update_scenarios(self, scenarios: List[dict]) -> None:
        """Re-populate the quick-launch sub-menu."""
        self._scenarios = list(scenarios)
        self._refresh_scenarios_menu()

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _build_menu(self) -> None:
        menu = QMenu()

        self._scenarios_menu = menu.addMenu("⚡ Запустить сценарий")
        self._refresh_scenarios_menu()

        menu.addSeparator()
        act_show = menu.addAction("🖥  Открыть AutoClick Studio")
        act_show.triggered.connect(self.show_window_requested)

        menu.addSeparator()
        act_quit = menu.addAction("✕  Выход")
        act_quit.triggered.connect(self.quit_requested)

        self._tray.setContextMenu(menu)

    def _refresh_scenarios_menu(self) -> None:
        self._scenarios_menu.clear()
        if not self._scenarios:
            no_act = self._scenarios_menu.addAction("(нет сценариев)")
            no_act.setEnabled(False)
            return
        for sc in self._scenarios:
            act = self._scenarios_menu.addAction(sc["name"])
            sc_id = sc["id"]
            act.triggered.connect(
                lambda checked=False, sid=sc_id: self.run_scenario_requested.emit(sid)
            )

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_window_requested.emit()

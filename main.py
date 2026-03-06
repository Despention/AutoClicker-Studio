"""
main.py — AutoClick Studio entry point.
"""
import sys
import os

# Allow imports from project root when run directly or from PyInstaller bundle.
if getattr(sys, "frozen", False):
    # Running inside PyInstaller bundle
    _base = sys._MEIPASS  # type: ignore[attr-defined]
else:
    _base = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _base)

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from ui.main_window import MainWindow

APP_STYLE = """
/* ── Base ─────────────────────────────────────────────────── */
QMainWindow, QWidget {
    background-color: #f0f2f5;
    color: #1a1d23;
    font-family: "Segoe UI", Arial, sans-serif;
}

QDialog {
    background-color: #f8f9fb;
    color: #1a1d23;
}

/* ── Toolbar ──────────────────────────────────────────────── */
QToolBar {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #2d3748, stop:1 #1a202c);
    border: none;
    padding: 4px 6px;
    spacing: 2px;
}

QToolButton {
    color: #cbd5e0;
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 500;
}
QToolButton:hover {
    background-color: rgba(255,255,255,0.12);
    color: #ffffff;
}
QToolButton:pressed {
    background-color: rgba(255,255,255,0.08);
}

QToolBar::separator {
    background: rgba(255,255,255,0.15);
    width: 1px;
    margin: 4px 4px;
}

/* ── GroupBox ─────────────────────────────────────────────── */
QGroupBox {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    margin-top: 14px;
    padding: 10px 10px 8px 10px;
    font-weight: 600;
    font-size: 12px;
    color: #2d3748;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    padding: 2px 6px;
    background-color: #ffffff;
    color: #4a5568;
    border-radius: 4px;
}

/* ── Scenario list (left panel) ───────────────────────────── */
QListWidget#scenarioList {
    background-color: transparent;
    border: none;
    outline: none;
    padding: 4px;
}
QListWidget#scenarioList::item {
    background-color: rgba(255,255,255,0.07);
    color: #cbd5e0;
    border-radius: 8px;
    padding: 8px 12px;
    margin: 2px 0px;
    font-size: 12px;
}
QListWidget#scenarioList::item:hover {
    background-color: rgba(255,255,255,0.14);
    color: #ffffff;
}
QListWidget#scenarioList::item:selected {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #3182ce, stop:1 #2b6cb0);
    color: #ffffff;
    font-weight: 600;
}

/* ── Table ────────────────────────────────────────────────── */
QTableWidget {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    gridline-color: #f0f2f5;
    selection-background-color: #ebf8ff;
    selection-color: #2b6cb0;
    outline: none;
}
QTableWidget::item {
    padding: 6px 8px;
    border: none;
}
QTableWidget::item:selected {
    background-color: #bee3f8;
    color: #1a365d;
}
QTableWidget::item:alternate {
    background-color: #f7fafc;
}

QHeaderView::section {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #f7fafc, stop:1 #edf2f7);
    color: #4a5568;
    border: none;
    border-bottom: 2px solid #e2e8f0;
    border-right: 1px solid #e2e8f0;
    padding: 6px 8px;
    font-weight: 700;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
QHeaderView::section:last {
    border-right: none;
}

/* ── Buttons ──────────────────────────────────────────────── */
QPushButton {
    background-color: #edf2f7;
    color: #2d3748;
    border: 1px solid #cbd5e0;
    border-radius: 6px;
    padding: 5px 14px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #e2e8f0;
    border-color: #a0aec0;
}
QPushButton:pressed {
    background-color: #cbd5e0;
}
QPushButton:disabled {
    background-color: #edf2f7;
    color: #a0aec0;
    border-color: #e2e8f0;
}

/* ── Inputs ───────────────────────────────────────────────── */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit {
    background-color: #ffffff;
    color: #2d3748;
    border: 1.5px solid #cbd5e0;
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 12px;
    selection-background-color: #bee3f8;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QTimeEdit:focus {
    border-color: #3182ce;
    background-color: #ffffff;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #cbd5e0;
    border-radius: 6px;
    selection-background-color: #bee3f8;
    selection-color: #1a365d;
}

/* ── Progress bar ─────────────────────────────────────────── */
QProgressBar {
    background-color: #e2e8f0;
    border: none;
    border-radius: 6px;
    height: 10px;
    text-align: center;
    font-size: 10px;
    color: #4a5568;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #38a169, stop:1 #48bb78);
    border-radius: 6px;
}

/* ── Status bar ───────────────────────────────────────────── */
QStatusBar {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                    stop:0 #2d3748, stop:1 #1a202c);
    color: #a0aec0;
    border: none;
    font-size: 11px;
    padding: 3px 10px;
}

/* ── Splitter handle ──────────────────────────────────────── */
QSplitter::handle {
    background-color: #e2e8f0;
    width: 1px;
}
QSplitter::handle:hover {
    background-color: #3182ce;
}

/* ── Scroll bars ──────────────────────────────────────────── */
QScrollBar:vertical {
    background: #f0f2f5;
    width: 8px;
    border-radius: 4px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #cbd5e0;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #a0aec0;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #f0f2f5;
    height: 8px;
    border-radius: 4px;
}
QScrollBar::handle:horizontal {
    background: #cbd5e0;
    border-radius: 4px;
    min-width: 30px;
}
QScrollBar::handle:horizontal:hover {
    background: #a0aec0;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

/* ── Tooltip ──────────────────────────────────────────────── */
QToolTip {
    background-color: #2d3748;
    color: #f7fafc;
    border: none;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 11px;
}

/* ── CheckBox ─────────────────────────────────────────────── */
QCheckBox {
    spacing: 6px;
    font-size: 12px;
    color: #2d3748;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #cbd5e0;
    border-radius: 4px;
    background-color: #ffffff;
}
QCheckBox::indicator:checked {
    background-color: #3182ce;
    border-color: #3182ce;
}
QCheckBox::indicator:hover {
    border-color: #3182ce;
}
"""


def main() -> None:
    # Enable HiDPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("AutoClick Studio")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("AutoClick")
    app.setQuitOnLastWindowClosed(False)   # Stay alive in tray after window close

    app.setStyleSheet(APP_STYLE)

    default_font = QFont("Segoe UI", 9)
    app.setFont(default_font)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

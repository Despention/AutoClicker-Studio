"""
main_window.py — Primary application window.

Layout:
 ┌──────────────────────────────────────────────────────┐
 │  Toolbar (new / rename / delete / export / import / schedule / save)│
 ├──────────────┬───────────────────────────────────────┤
 │ Scenario list│  RecorderWidget (REC/STOP/PLAY)       │
 │              ├───────────────────────────────────────┤
 │              │  StepsEditor (table + toolbar)        │
 └──────────────┴───────────────────────────────────────┘
 │  StatusBar                                           │
 └──────────────────────────────────────────────────────┘
"""
from typing import Optional, List

from PyQt6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QSplitter,
    QStatusBar,
    QToolBar,
    QVBoxLayout,
    QWidget,
    QApplication,
)
from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QAction, QCloseEvent, QColor, QFont, QPalette

from database.db import initialize_db
from database.models import (
    Scenario,
    ScenarioRepository,
    Step,
    StepRepository,
    ScheduleRepository,
)
from core.player import PlayerThread
from core.scheduler import SchedulerEngine
from utils.exporter import export_scenario, import_scenario
from utils.hotkey_manager import HotkeyManager
from ui.recorder_widget import RecorderWidget
from ui.steps_editor import StepsEditor
from ui.scheduler_dialog import SchedulerDialog
from ui.tray_icon import TrayIcon


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoClick Studio")
        self.resize(1150, 720)
        self.setMinimumSize(820, 520)

        self._current_scenario: Optional[Scenario] = None
        self._bg_player: Optional[PlayerThread] = None
        self._hotkey_mgr = HotkeyManager()
        self._scheduler  = SchedulerEngine()
        self._scheduler.scenario_triggered.connect(self._run_scenario_by_id)

        initialize_db()
        self._build_ui()

        # System tray — must be created before _load_scenarios() which calls it
        self._tray = TrayIcon(self)
        self._tray.show_window_requested.connect(self._show_window)
        self._tray.quit_requested.connect(self._quit_app)
        self._tray.run_scenario_requested.connect(self._run_scenario_by_id)
        self._tray.show()

        self._load_scenarios()
        self._scheduler.start()

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        # ---- Toolbar ----
        tb = QToolBar("Основные действия")
        tb.setMovable(False)
        tb.setIconSize(__import__('PyQt6.QtCore', fromlist=['QSize']).QSize(16, 16))
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        tb.setFixedHeight(44)
        self.addToolBar(tb)

        # Branding label inside toolbar
        brand = QLabel("  ⚡ AutoClick Studio")
        brand_font = QFont("Segoe UI", 13)
        brand_font.setBold(True)
        brand.setFont(brand_font)
        brand.setStyleSheet("color: #63b3ed; padding-right: 16px;")
        tb.addWidget(brand)

        sep_widget = QWidget()
        sep_widget.setFixedWidth(4)
        tb.addWidget(sep_widget)

        def act(label: str, slot, tip: str = "") -> QAction:
            a = QAction(label, self)
            a.setToolTip(tip)
            a.triggered.connect(slot)
            tb.addAction(a)
            return a

        self._act_new      = act("➕ Новый",          self._new_scenario,    "Создать новый сценарий")
        self._act_rename   = act("✏ Переименовать",   self._rename_scenario, "Переименовать выбранный сценарий")
        self._act_delete   = act("🗑 Удалить",         self._delete_scenario, "Удалить выбранный сценарий")
        tb.addSeparator()
        self._act_save     = act("💾 Сохранить",       self._save_current,    "Сохранить шаги в базу данных")
        tb.addSeparator()
        self._act_export   = act("⬆ Экспорт",         self._export_scenario, "Экспорт сценария в JSON")
        self._act_import   = act("⬇ Импорт",          self._import_scenario, "Импорт сценария из JSON")
        tb.addSeparator()
        self._act_schedule = act("🕐 Планировщик",     self._open_scheduler,  "Настроить расписание / горячую клавишу")

        # ---- Central widget ----
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Left sidebar (dark) ──────────────────────────────────
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        sidebar.setStyleSheet("""
            QWidget#sidebar {
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                                stop:0 #1a202c, stop:1 #2d3748);
            }
        """)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        # Sidebar header
        sc_header = QWidget()
        sc_header.setFixedHeight(44)
        sc_header.setStyleSheet(
            "background-color: rgba(0,0,0,0.25); border-bottom: 1px solid rgba(255,255,255,0.08);"
        )
        sc_header_layout = QHBoxLayout(sc_header)
        sc_header_layout.setContentsMargins(14, 0, 14, 0)
        lbl_sc = QLabel("СЦЕНАРИИ")
        lbl_sc_font = QFont("Segoe UI", 9)
        lbl_sc_font.setBold(True)
        lbl_sc_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.5)
        lbl_sc.setFont(lbl_sc_font)
        lbl_sc.setStyleSheet("color: #718096; letter-spacing: 1px;")
        sc_header_layout.addWidget(lbl_sc)
        sidebar_layout.addWidget(sc_header)

        # Scenario list
        self._list_scenarios = QListWidget()
        self._list_scenarios.setObjectName("scenarioList")
        self._list_scenarios.setFrameShape(QFrame.Shape.NoFrame)
        self._list_scenarios.currentRowChanged.connect(self._on_scenario_selected)
        sidebar_layout.addWidget(self._list_scenarios)

        # Sidebar footer hint
        footer_lbl = QLabel("Двойной клик — переименовать")
        footer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_lbl.setStyleSheet(
            "color: #4a5568; font-size: 10px; padding: 6px 0;"
        )
        sidebar_layout.addWidget(footer_lbl)

        main_layout.addWidget(sidebar)

        # Thin separator line
        vline = QFrame()
        vline.setFrameShape(QFrame.Shape.VLine)
        vline.setFrameShadow(QFrame.Shadow.Plain)
        vline.setStyleSheet("color: #1a202c;")
        vline.setFixedWidth(1)
        main_layout.addWidget(vline)

        # ── Right content area ───────────────────────────────────
        right_panel = QWidget()
        right_panel.setObjectName("rightPanel")
        right_panel.setStyleSheet("QWidget#rightPanel { background-color: #f0f2f5; }")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(12, 10, 12, 10)
        right_layout.setSpacing(10)

        self._recorder_widget = RecorderWidget()
        self._recorder_widget.recording_finished.connect(self._on_recording_done)
        self._recorder_widget.playback_finished.connect(self._on_playback_done)
        self._recorder_widget.step_highlight.connect(self._on_step_highlight)
        right_layout.addWidget(self._recorder_widget)

        # Steps section header
        steps_header = QWidget()
        steps_header.setFixedHeight(32)
        steps_h_layout = QHBoxLayout(steps_header)
        steps_h_layout.setContentsMargins(0, 0, 0, 0)
        lbl_steps = QLabel("Шаги сценария")
        f = QFont("Segoe UI", 11)
        f.setBold(True)
        lbl_steps.setFont(f)
        lbl_steps.setStyleSheet("color: #2d3748;")
        steps_h_layout.addWidget(lbl_steps)
        steps_h_layout.addStretch()
        self._lbl_step_count = QLabel("")
        self._lbl_step_count.setStyleSheet(
            "background:#e2e8f0; color:#4a5568; border-radius:10px;"
            "padding:2px 10px; font-size:11px;"
        )
        steps_h_layout.addWidget(self._lbl_step_count)
        right_layout.addWidget(steps_header)

        self._steps_editor = StepsEditor()
        self._steps_editor.steps_changed.connect(self._on_steps_changed)
        right_layout.addWidget(self._steps_editor, stretch=1)

        main_layout.addWidget(right_panel, stretch=1)

        # Status bar
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Добро пожаловать в AutoClick Studio")

    # ------------------------------------------------------------------
    # Scenario list management
    # ------------------------------------------------------------------

    def _load_scenarios(self) -> None:
        self._list_scenarios.clear()
        scenarios = ScenarioRepository.get_all()
        for sc in scenarios:
            item = QListWidgetItem(sc.name)
            item.setData(Qt.ItemDataRole.UserRole, sc.id)
            self._list_scenarios.addItem(item)

        # Update tray
        self._tray.update_scenarios(
            [{"id": sc.id, "name": sc.name} for sc in scenarios]
        )

        # Re-register hotkeys
        self._hotkey_mgr.clear()
        for sc in scenarios:
            if sc.hotkey:
                sc_id = sc.id
                self._hotkey_mgr.register(
                    sc.hotkey,
                    lambda sid=sc_id: self._run_scenario_by_id(sid),
                )

    def _select_scenario_by_id(self, sc_id: int) -> None:
        for i in range(self._list_scenarios.count()):
            item = self._list_scenarios.item(i)
            if item and item.data(Qt.ItemDataRole.UserRole) == sc_id:
                self._list_scenarios.setCurrentRow(i)
                return

    @pyqtSlot(int)
    def _on_scenario_selected(self, row: int) -> None:
        if row < 0:
            self._current_scenario = None
            self._steps_editor.set_steps([])
            self._recorder_widget.set_steps([])
            self._lbl_step_count.setVisible(False)
            return
        item = self._list_scenarios.item(row)
        if item is None:
            return
        sc_id = item.data(Qt.ItemDataRole.UserRole)
        self._current_scenario = ScenarioRepository.get_by_id(sc_id)
        if self._current_scenario is None:
            return

        steps = StepRepository.get_by_scenario(sc_id)
        step_dicts = self._steps_to_dicts(steps)
        self._steps_editor.set_steps(step_dicts)
        self._recorder_widget.set_steps(step_dicts)
        n = len(steps)
        # Update badge
        self._lbl_step_count.setText(f"{n} шаг{'ов' if n % 10 != 1 or 11 <= n % 100 <= 19 else ''}")
        self._lbl_step_count.setVisible(n > 0)
        self._status.showMessage(
            f"Сценарий: «{self._current_scenario.name}» — {n} шаг{'ов' if n % 10 != 1 else ''}"
        )

    # ------------------------------------------------------------------
    # Recording / playback callbacks
    # ------------------------------------------------------------------

    @pyqtSlot(list)
    def _on_recording_done(self, steps: List[dict]) -> None:
        self._steps_editor.set_steps(steps)
        self._status.showMessage(f"Записано {len(steps)} шагов — нажмите «Сохранить»")

    @pyqtSlot(bool, str)
    def _on_playback_done(self, success: bool, message: str) -> None:
        if success:
            self._status.showMessage("Воспроизведение завершено")
        else:
            self._status.showMessage(f"Остановлено: {message}")

    @pyqtSlot(int)
    def _on_step_highlight(self, index: int) -> None:
        self._steps_editor.highlight_row(index)

    def _on_steps_changed(self) -> None:
        # Refresh step count badge
        n = len(self._steps_editor.get_steps())
        self._lbl_step_count.setText(f"{n} шаг{'ов' if n % 10 != 1 or 11 <= n % 100 <= 19 else ''}")
        self._lbl_step_count.setVisible(n > 0)
        # Mark unsaved changes in title
        title = self.windowTitle()
        if not title.endswith(" *"):
            self.setWindowTitle(title + " *")

    # ------------------------------------------------------------------
    # Toolbar actions
    # ------------------------------------------------------------------

    def _new_scenario(self) -> None:
        name, ok = QInputDialog.getText(self, "Новый сценарий", "Название сценария:")
        if ok and name.strip():
            sc = ScenarioRepository.create(name.strip())
            self._load_scenarios()
            self._select_scenario_by_id(sc.id)

    def _rename_scenario(self) -> None:
        if not self._current_scenario:
            self._warn("Выберите сценарий для переименования.")
            return
        name, ok = QInputDialog.getText(
            self, "Переименовать", "Новое название:",
            text=self._current_scenario.name,
        )
        if ok and name.strip():
            sc_id = self._current_scenario.id
            self._current_scenario.name = name.strip()
            ScenarioRepository.update(self._current_scenario)
            self._load_scenarios()
            self._select_scenario_by_id(sc_id)

    def _delete_scenario(self) -> None:
        if not self._current_scenario:
            self._warn("Выберите сценарий для удаления.")
            return
        reply = QMessageBox.question(
            self,
            "Удаление",
            f"Вы уверены, что хотите удалить «{self._current_scenario.name}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            old_hotkey = self._current_scenario.hotkey or ""
            ScenarioRepository.delete(self._current_scenario.id)
            self._hotkey_mgr.unregister(old_hotkey)
            self._current_scenario = None
            self._load_scenarios()
            self._steps_editor.set_steps([])
            self._recorder_widget.set_steps([])

    def _save_current(self) -> None:
        if not self._current_scenario:
            self._warn("Нет выбранного сценария.")
            return
        steps_dicts = self._steps_editor.get_steps()
        steps = self._dicts_to_steps(steps_dicts, self._current_scenario.id)
        StepRepository.save_steps(self._current_scenario.id, steps)
        self.setWindowTitle(self.windowTitle().rstrip(" *"))
        self._status.showMessage("Сценарий сохранён")

    def _export_scenario(self) -> None:
        if not self._current_scenario:
            self._warn("Выберите сценарий для экспорта.")
            return
        self._save_current()
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт сценария",
            f"{self._current_scenario.name}.json",
            "JSON файлы (*.json)",
        )
        if path:
            if export_scenario(self._current_scenario.id, path):
                self._status.showMessage(f"Экспортировано → {path}")
            else:
                QMessageBox.critical(self, "Ошибка", "Не удалось экспортировать сценарий.")

    def _import_scenario(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Импорт сценария", "", "JSON файлы (*.json)"
        )
        if not path:
            return
        try:
            sc = import_scenario(path)
            self._load_scenarios()
            self._select_scenario_by_id(sc.id)
            self._status.showMessage(f"Импортировано: «{sc.name}»")
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка импорта", str(exc))

    def _open_scheduler(self) -> None:
        if not self._current_scenario:
            self._warn("Выберите сценарий для настройки расписания.")
            return
        # Load existing schedule
        row = ScheduleRepository.get_by_scenario(self._current_scenario.id)
        existing = {}
        if row:
            existing = {
                "schedule_type": row["schedule_type"],
                "schedule_value": row["schedule_value"],
            }
        existing["hotkey"] = self._current_scenario.hotkey or ""

        dlg = SchedulerDialog(self._current_scenario.name, existing, parent=self)
        if dlg.exec() and (result := dlg.get_result()):
            sc_id = self._current_scenario.id

            # Update hotkey
            old_hotkey = self._current_scenario.hotkey or ""
            new_hotkey = result.get("hotkey", "").strip()
            if old_hotkey:
                self._hotkey_mgr.unregister(old_hotkey)
            self._current_scenario.hotkey = new_hotkey or None
            ScenarioRepository.update(self._current_scenario)
            if new_hotkey:
                self._hotkey_mgr.register(
                    new_hotkey,
                    lambda sid=sc_id: self._run_scenario_by_id(sid),
                )

            # Update schedule
            stype  = result.get("schedule_type", "")
            svalue = result.get("schedule_value", "")
            if stype:
                ScheduleRepository.upsert(sc_id, stype, svalue)
                self._scheduler.add_job(sc_id, stype, svalue)

            self._status.showMessage("Расписание и горячая клавиша сохранены")

    # ------------------------------------------------------------------
    # Background playback (from hotkey / tray / scheduler)
    # ------------------------------------------------------------------

    @pyqtSlot(int)
    def _run_scenario_by_id(self, scenario_id: int) -> None:
        if self._bg_player and self._bg_player.isRunning():
            return  # Already running something
        sc = ScenarioRepository.get_by_id(scenario_id)
        if sc is None:
            return
        steps = StepRepository.get_by_scenario(scenario_id)
        if not steps:
            return
        step_dicts = self._steps_to_dicts(steps)
        self._bg_player = PlayerThread(step_dicts)
        self._bg_player.finished_playing.connect(
            lambda ok, msg, name=sc.name: self._tray.notify(
                "AutoClick Studio",
                f"«{name}» завершён" if ok else f"«{name}» остановлен: {msg}",
            )
        )
        self._bg_player.start()

    # ------------------------------------------------------------------
    # Window management
    # ------------------------------------------------------------------

    def _show_window(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def _quit_app(self) -> None:
        """Stop all threads/listeners then exit the process."""
        self._hotkey_mgr.clear()
        self._scheduler.stop()
        # Stop any active recorder
        if self._recorder_widget._recorder and self._recorder_widget._recorder.isRunning():
            self._recorder_widget._recorder.stop()
            self._recorder_widget._recorder.wait(2000)
        # Stop any active player
        if self._recorder_widget._player and self._recorder_widget._player.isRunning():
            self._recorder_widget._player.stop()
            self._recorder_widget._player.wait(2000)
        if self._bg_player and self._bg_player.isRunning():
            self._bg_player.stop()
            self._bg_player.wait(2000)
        self._tray.hide()
        QApplication.quit()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        msg = QMessageBox(self)
        msg.setWindowTitle("AutoClick Studio")
        msg.setText("Куда свернуть приложение?")
        msg.setInformativeText(
            "Свернуть в трей — горячие клавиши и расписание продолжат работать.\n"
            "Завершить — процесс полностью останавливается."
        )
        btn_tray = msg.addButton("📥  В трей", QMessageBox.ButtonRole.AcceptRole)
        btn_quit = msg.addButton("✕  Завершить",  QMessageBox.ButtonRole.DestructiveRole)
        msg.addButton("Точка отмены",  QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(btn_tray)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked is btn_tray:
            event.ignore()
            self.hide()
            self._tray.notify(
                "AutoClick Studio",
                "Приложение работает в фоне. Дважды щёлкните по иконке для открытия.",
            )
        elif clicked is btn_quit:
            event.ignore()   # We handle exit ourselves to stop threads first
            self._quit_app()
        else:
            event.ignore()   # Cancel — do nothing

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _steps_to_dicts(steps: List[Step]) -> List[dict]:
        result = []
        for s in steps:
            d = {
                "type": s.type,
                "delay": s.delay_ms / 1000.0,
                "anchor_path": s.anchor_path,
            }
            d.update(s.params)
            result.append(d)
        return result

    @staticmethod
    def _dicts_to_steps(dicts: List[dict], scenario_id: int) -> List[Step]:
        steps = []
        for i, d in enumerate(dicts):
            params = {
                k: v for k, v in d.items()
                if k not in ("type", "delay", "delay_ms", "anchor_path")
            }
            step = Step(
                id=None,
                scenario_id=scenario_id,
                order_num=i,
                type=d.get("type", "click"),
                params=params,
                delay_ms=int(round(d.get("delay", 0.0) * 1000)),
                anchor_path=d.get("anchor_path") or None,
            )
            steps.append(step)
        return steps

    def _warn(self, message: str) -> None:
        QMessageBox.warning(self, "Внимание", message)

"""
recorder_widget.py — REC / STOP / PLAY control panel.
Connects RecorderThread and PlayerThread to UI buttons.
"""
from typing import List

from PyQt6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont

from core.recorder import RecorderThread
from core.player import PlayerThread


class RecorderWidget(QWidget):
    """Top control bar: record, stop, play a macro."""

    recording_finished = pyqtSignal(list)       # list[dict] of steps
    playback_finished  = pyqtSignal(bool, str)  # success, message
    step_highlight     = pyqtSignal(int)         # step index to highlight

    def __init__(self, parent=None):
        super().__init__(parent)
        self._steps: List[dict] = []
        self._recorder: RecorderThread | None = None
        self._player:   PlayerThread   | None = None
        self._elapsed = 0
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._build_ui()

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("Управление")
        inner = QVBoxLayout(group)
        inner.setSpacing(10)

        # ── Top row: status pill + buttons ───────────────────────────
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self._lbl_status = QLabel("Готов")
        self._lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_status.setFixedHeight(34)
        self._lbl_status.setMinimumWidth(130)
        self._lbl_status.setStyleSheet(
            "background:#e2e8f0; color:#4a5568; border-radius:8px;"
            "font-size:12px; font-weight:600; padding:0 14px;"
        )
        top_row.addWidget(self._lbl_status)

        top_row.addStretch()

        self._btn_rec  = self._make_btn("⏺  REC",  "#e53e3e", "#c53030", self._start_recording)
        self._btn_stop = self._make_btn("⏹  STOP", "#718096", "#4a5568", self._stop_all)
        self._btn_play = self._make_btn("▶  PLAY", "#38a169", "#276749", self._start_playback)

        self._btn_stop.setEnabled(False)
        self._btn_play.setEnabled(False)

        for btn in (self._btn_rec, self._btn_stop, self._btn_play):
            top_row.addWidget(btn)

        inner.addLayout(top_row)

        # ── Divider ───────────────────────────────────────────────────
        from PyQt6.QtWidgets import QFrame
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet("color: #e2e8f0;")
        inner.addWidget(divider)

        # ── Bottom row: options ───────────────────────────────────────
        opts = QHBoxLayout()
        opts.setSpacing(12)
        self._chk_anchors = QCheckBox("Скриншот-якоря")
        opts.addWidget(self._chk_anchors)
        opts.addStretch()

        lbl_repeat = QLabel("Повторений:")
        lbl_repeat.setStyleSheet("color:#4a5568; font-size:12px;")
        self._spin_repeat = QSpinBox()
        self._spin_repeat.setRange(1, 999)
        self._spin_repeat.setValue(1)
        self._spin_repeat.setFixedWidth(64)
        opts.addWidget(lbl_repeat)
        opts.addWidget(self._spin_repeat)
        inner.addLayout(opts)

        # ── Progress ──────────────────────────────────────────────────
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        self._progress.setTextVisible(True)
        self._progress.setFixedHeight(12)
        inner.addWidget(self._progress)

        self._lbl_step = QLabel("")
        self._lbl_step.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_step.setStyleSheet("color:#718096; font-size:11px;")
        inner.addWidget(self._lbl_step)

        outer.addWidget(group)
        inner.addWidget(self._lbl_step)

        outer.addWidget(group)

    @staticmethod
    def _make_btn(text: str, color: str, hover: str, slot) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedHeight(36)
        btn.setMinimumWidth(100)
        btn.setStyleSheet(
            f"QPushButton {{ background-color: {color}; color: white;"
            f"font-weight: 700; font-size: 12px;"
            f"border: none; border-radius: 8px; padding: 0 18px; }}"
            f"QPushButton:hover {{ background-color: {hover}; }}"
            f"QPushButton:pressed {{ background-color: {hover}; }}"
            f"QPushButton:disabled {{ background-color: #cbd5e0; color: #a0aec0; }}"
        )
        btn.clicked.connect(slot)
        return btn

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_steps(self, steps: List[dict]) -> None:
        self._steps = list(steps)
        self._btn_play.setEnabled(bool(self._steps))

    def get_steps(self) -> List[dict]:
        return list(self._steps)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _start_recording(self) -> None:
        if self._recorder and self._recorder.isRunning():
            return
        self._elapsed = 0
        self._set_status("⏺  Запись...", "rec")
        self._set_buttons(rec=False, stop=True, play=False)
        self._timer.start()

        self._recorder = RecorderThread(
            capture_anchors=self._chk_anchors.isChecked()
        )
        self._recorder.finished_recording.connect(self._on_recording_done)
        self._recorder.start()

    def _stop_all(self) -> None:
        if self._recorder and self._recorder.isRunning():
            self._recorder.stop()
            self._timer.stop()
        if self._player and self._player.isRunning():
            self._player.stop()

    def _start_playback(self) -> None:
        if not self._steps:
            return
        if self._player and self._player.isRunning():
            return

        total = len(self._steps)
        self._set_status("▶  Воспроизведение...", "play")
        self._set_buttons(rec=False, stop=True, play=False)
        self._progress.setMaximum(total)
        self._progress.setValue(0)
        self._progress.setVisible(True)

        self._player = PlayerThread(
            self._steps, repeat=self._spin_repeat.value()
        )
        self._player.progress.connect(self._on_progress)
        self._player.step_started.connect(self.step_highlight.emit)
        self._player.finished_playing.connect(self._on_playback_done)
        self._player.start()

    # ------------------------------------------------------------------
    # Internal callbacks
    # ------------------------------------------------------------------

    def _on_recording_done(self, steps: List[dict]) -> None:
        self._steps = steps
        n = len(steps)
        self._set_status(f"✓  {n} шаг{'\u043e\u0432' if n % 10 != 1 else ''}", "done")
        self._set_buttons(rec=True, stop=False, play=bool(steps))
        self.recording_finished.emit(steps)

    def _on_progress(self, current: int, total: int) -> None:
        self._progress.setValue(current)
        self._lbl_step.setText(f"Шаг {current} из {total}")

    def _on_playback_done(self, success: bool, message: str) -> None:
        self._progress.setVisible(False)
        self._lbl_step.setText("")
        if success:
            self._set_status("✓  Готов", "idle")
        else:
            self._set_status(f"✕  {message[:30]}", "error")
        self._set_buttons(rec=True, stop=False, play=bool(self._steps))
        self.playback_finished.emit(success, message)

    def _tick(self) -> None:
        self._elapsed += 1
        self._set_status(f"⏺  Запись  {self._elapsed}с", "rec")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    _STATUS_STYLES = {
        "idle":  "background:#e2e8f0; color:#4a5568;",
        "rec":   "background:#fed7d7; color:#c53030;",
        "play":  "background:#c6f6d5; color:#276749;",
        "done":  "background:#c6f6d5; color:#276749;",
        "error": "background:#feebc8; color:#c05621;",
    }

    def _set_status(self, text: str, kind: str = "idle") -> None:
        base = (
            "border-radius:8px; font-size:12px; font-weight:600; padding:0 14px;"
        )
        style = self._STATUS_STYLES.get(kind, self._STATUS_STYLES["idle"])
        self._lbl_status.setStyleSheet(base + style)
        self._lbl_status.setText(text)

    def _set_buttons(self, rec: bool, stop: bool, play: bool) -> None:
        self._btn_rec.setEnabled(rec)
        self._btn_stop.setEnabled(stop)
        self._btn_play.setEnabled(play)

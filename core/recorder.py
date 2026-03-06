"""
recorder.py — Captures mouse and keyboard events using pynput.
Runs inside a QThread so PyQt6 UI stays responsive.
"""
import time
from typing import List, Dict, Any

from PyQt6.QtCore import QThread, pyqtSignal
from pynput import mouse, keyboard


class RecorderThread(QThread):
    """Records user actions into a list of step dictionaries."""

    step_recorded = pyqtSignal(dict)        # emitted after each individual step
    finished_recording = pyqtSignal(list)   # emitted with full step list on stop

    def __init__(self, capture_anchors: bool = False, parent=None):
        super().__init__(parent)
        self.capture_anchors = capture_anchors
        self._steps: List[Dict[str, Any]] = []
        self._last_time: float = 0.0
        self._running = False
        self._mouse_listener = None
        self._keyboard_listener = None

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_delay(self) -> float:
        now = time.time()
        delay = round(now - self._last_time, 3) if self._last_time else 0.0
        self._last_time = now
        return delay

    def _record(self, step: dict) -> None:
        self._steps.append(step)
        self.step_recorded.emit(step)

    # ------------------------------------------------------------------
    # pynput callbacks
    # ------------------------------------------------------------------

    def _on_click(self, x: int, y: int, button, pressed: bool):
        if not self._running:
            return
        if pressed:
            self._record({
                "type": "click",
                "x": x,
                "y": y,
                "button": button.name,   # "left" | "right" | "middle"
                "delay": self._get_delay(),
            })

    def _on_scroll(self, x: int, y: int, dx: int, dy: int):
        if not self._running:
            return
        self._record({
            "type": "scroll",
            "x": x,
            "y": y,
            "dx": dx,
            "dy": dy,
            "delay": self._get_delay(),
        })

    def _on_press(self, key):
        if not self._running:
            return
        delay = self._get_delay()
        try:
            char = key.char
            if char is not None:
                self._record({"type": "type", "text": char, "delay": delay})
        except AttributeError:
            # Special key (enter, ctrl, etc.)
            name = key.name if hasattr(key, "name") else str(key)
            self._record({"type": "key", "key": name, "delay": delay})

    # ------------------------------------------------------------------
    # QThread entry point
    # ------------------------------------------------------------------

    def run(self) -> None:
        self._steps = []
        self._last_time = time.time()
        self._running = True

        self._mouse_listener = mouse.Listener(
            on_click=self._on_click,
            on_scroll=self._on_scroll,
        )
        self._keyboard_listener = keyboard.Listener(
            on_press=self._on_press,
        )
        self._mouse_listener.start()
        self._keyboard_listener.start()

        while self._running:
            time.sleep(0.05)

        self._mouse_listener.stop()
        self._keyboard_listener.stop()
        self._mouse_listener.join(timeout=2)
        self._keyboard_listener.join(timeout=2)

        self.finished_recording.emit(list(self._steps))

    def stop(self) -> None:
        self._running = False

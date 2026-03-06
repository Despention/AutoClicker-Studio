"""
player.py — Replays recorded steps via pyautogui.
Runs in a QThread; supports a stop-flag and pyautogui FAILSAFE.
"""
import time
from typing import List, Dict, Any, Optional

import pyautogui
from PyQt6.QtCore import QThread, pyqtSignal

# Built-in pyautogui FAILSAFE: move mouse to any corner to abort.
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.0   # We manage our own delays.

# Map pynput key names → pyautogui key names
PYNPUT_TO_PYAUTOGUI: Dict[str, str] = {
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "shift": "shift",
    "shift_r": "shift",
    "alt_l": "alt",
    "alt_r": "alt",
    "super_l": "win",
    "super_r": "win",
    "enter": "return",
    "esc": "escape",
    "backspace": "backspace",
    "tab": "tab",
    "space": "space",
    "delete": "delete",
    "home": "home",
    "end": "end",
    "page_up": "pageup",
    "page_down": "pagedown",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "caps_lock": "capslock",
    "f1": "f1",  "f2": "f2",  "f3": "f3",  "f4": "f4",
    "f5": "f5",  "f6": "f6",  "f7": "f7",  "f8": "f8",
    "f9": "f9",  "f10": "f10","f11": "f11","f12": "f12",
}


class PlayerThread(QThread):
    """Executes a list of step dicts via pyautogui, emitting progress signals."""

    step_started   = pyqtSignal(int)           # step index
    step_finished  = pyqtSignal(int)           # step index
    progress       = pyqtSignal(int, int)      # current, total
    finished_playing = pyqtSignal(bool, str)   # success, message

    def __init__(
        self,
        steps: List[Dict[str, Any]],
        *,
        anchor_check: bool = True,
        on_anchor_fail: str = "skip",   # "skip" | "stop"
        repeat: int = 1,
        parent=None,
    ):
        super().__init__(parent)
        self.steps = list(steps)
        self.anchor_check = anchor_check
        self.on_anchor_fail = on_anchor_fail
        self.repeat = max(1, repeat)
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    # ------------------------------------------------------------------
    # QThread entry point
    # ------------------------------------------------------------------

    def run(self) -> None:
        total = len(self.steps)
        try:
            for iteration in range(self.repeat):
                for i, step in enumerate(self.steps):
                    if self._stop:
                        self.finished_playing.emit(False, "Остановлено пользователем")
                        return

                    self.step_started.emit(i)
                    self.progress.emit(i + 1, total)

                    # Delay
                    delay = step.get("delay", 0.0)
                    if delay > 0:
                        self._interruptible_sleep(delay)

                    if self._stop:
                        self.finished_playing.emit(False, "Остановлено пользователем")
                        return

                    # Screenshot-anchor check
                    anchor_path = step.get("anchor_path")
                    if self.anchor_check and anchor_path:
                        from core.screenshot_anchor import check_anchor
                        if not check_anchor(anchor_path):
                            if self.on_anchor_fail == "stop":
                                self.finished_playing.emit(
                                    False, f"Шаг {i + 1}: якорь не найден на экране"
                                )
                                return
                            # else: skip this step
                            self.step_finished.emit(i)
                            continue

                    self._execute_step(step)
                    self.step_finished.emit(i)

            self.finished_playing.emit(True, "")

        except pyautogui.FailSafeException:
            self.finished_playing.emit(
                False, "Аварийная остановка (мышь в углу экрана)"
            )
        except Exception as exc:  # noqa: BLE001
            self.finished_playing.emit(False, str(exc))

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _interruptible_sleep(self, seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            if self._stop:
                return
            time.sleep(0.01)

    def _execute_step(self, step: dict) -> None:
        t = step.get("type", "")

        if t == "click":
            btn = step.get("button", "left")
            pyautogui.click(step.get("x", 0), step.get("y", 0), button=btn)

        elif t == "move":
            pyautogui.moveTo(step.get("x", 0), step.get("y", 0))

        elif t == "type":
            text = step.get("text", "")
            if text:
                try:
                    import pyperclip
                    pyperclip.copy(text)
                    pyautogui.hotkey("ctrl", "v")
                except Exception:
                    pyautogui.typewrite(text, interval=0.05)

        elif t == "key":
            raw_key = step.get("key", "")
            key = PYNPUT_TO_PYAUTOGUI.get(raw_key, raw_key)
            if key:
                pyautogui.press(key)

        elif t == "scroll":
            pyautogui.scroll(
                step.get("dy", 0),
                x=step.get("x"),
                y=step.get("y"),
            )

        elif t == "hotkey":
            keys = step.get("keys", [])
            mapped = [PYNPUT_TO_PYAUTOGUI.get(k, k) for k in keys]
            if mapped:
                pyautogui.hotkey(*mapped)

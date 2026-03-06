"""
hotkey_manager.py — Global hotkey registration via pynput.GlobalHotKeys.

Hotkey string format (pynput):  '<ctrl>+<shift>+r'
"""
import threading
from typing import Callable, Dict, Optional

from pynput import keyboard


class HotkeyManager:
    """Manages a set of global hotkey bindings.

    Each call to register() or unregister() restarts the underlying
    pynput.GlobalHotKeys listener so the new bindings take effect.
    """

    def __init__(self):
        self._bindings: Dict[str, Callable] = {}
        self._listener: Optional[keyboard.GlobalHotKeys] = None
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register(self, hotkey: str, callback: Callable) -> None:
        """Bind *hotkey* to *callback*.  Replaces any existing binding."""
        if not hotkey:
            return
        self._bindings[hotkey] = callback
        self._restart()

    def unregister(self, hotkey: str) -> None:
        """Remove the binding for *hotkey* (no-op if not registered)."""
        if hotkey and hotkey in self._bindings:
            del self._bindings[hotkey]
            self._restart()

    def clear(self) -> None:
        """Remove all bindings and stop the listener."""
        self._bindings.clear()
        self._stop_listener()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _restart(self) -> None:
        self._stop_listener()
        if not self._bindings:
            return
        try:
            self._listener = keyboard.GlobalHotKeys(dict(self._bindings))
            self._thread = threading.Thread(
                target=self._listener.run, daemon=True, name="HotkeyManager"
            )
            self._thread.start()
        except Exception:
            # Silently ignore errors from invalid hotkey strings.
            self._listener = None
            self._thread = None

    def _stop_listener(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

"""
scheduler.py — Background task scheduler powered by the 'schedule' library.
Emits a Qt signal when a scenario should run.
"""
import threading
import time
from typing import Dict, Optional

import schedule as _schedule
from PyQt6.QtCore import QObject, pyqtSignal


class SchedulerEngine(QObject):
    """Runs schedule.run_pending() in a daemon thread; emits scenario_triggered."""

    scenario_triggered = pyqtSignal(int)   # scenario_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scheduler = _schedule.Scheduler()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._jobs: Dict[int, _schedule.Job] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_job(self, scenario_id: int, schedule_type: str, schedule_value: str) -> None:
        """Register or replace a schedule for *scenario_id*."""
        self.remove_job(scenario_id)

        def trigger() -> None:
            self.scenario_triggered.emit(scenario_id)

        job: Optional[_schedule.Job] = None

        if schedule_type == "interval_minutes":
            minutes = max(1, int(schedule_value))
            job = self._scheduler.every(minutes).minutes.do(trigger)

        elif schedule_type == "hourly":
            job = self._scheduler.every().hour.do(trigger)

        elif schedule_type == "daily":
            # schedule_value = "HH:MM"
            job = self._scheduler.every().day.at(schedule_value).do(trigger)

        elif schedule_type == "weekly":
            # schedule_value = "monday,HH:MM"
            try:
                day_part, time_part = schedule_value.split(",", 1)
                day_part  = day_part.strip().lower()
                time_part = time_part.strip()
                job = getattr(self._scheduler.every(), day_part).at(time_part).do(trigger)
            except (ValueError, AttributeError):
                pass

        if job:
            self._jobs[scenario_id] = job

    def remove_job(self, scenario_id: int) -> None:
        if scenario_id in self._jobs:
            self._scheduler.cancel_job(self._jobs.pop(scenario_id))

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _loop(self) -> None:
        while self._running:
            self._scheduler.run_pending()
            time.sleep(0.5)

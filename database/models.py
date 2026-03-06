import json
from dataclasses import dataclass, field
from typing import Optional, List

from database.db import get_connection


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class Step:
    id: Optional[int]
    scenario_id: int
    order_num: int
    type: str
    params: dict
    delay_ms: int = 0
    anchor_path: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "order_num": self.order_num,
            "type": self.type,
            "params": self.params,
            "delay_ms": self.delay_ms,
            "anchor_path": self.anchor_path,
        }

    @classmethod
    def from_row(cls, row) -> "Step":
        return cls(
            id=row["id"],
            scenario_id=row["scenario_id"],
            order_num=row["order_num"],
            type=row["type"],
            params=json.loads(row["params_json"] or "{}"),
            delay_ms=row["delay_ms"],
            anchor_path=row["anchor_path"],
        )


@dataclass
class Scenario:
    id: Optional[int]
    name: str
    created_at: str = ""
    hotkey: Optional[str] = None

    def to_dict(self, steps: Optional[List[Step]] = None) -> dict:
        return {
            "name": self.name,
            "created_at": self.created_at,
            "hotkey": self.hotkey,
            "steps": [s.to_dict() for s in (steps or [])],
        }

    @classmethod
    def from_row(cls, row) -> "Scenario":
        return cls(
            id=row["id"],
            name=row["name"],
            created_at=row["created_at"],
            hotkey=row["hotkey"],
        )


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------

class ScenarioRepository:
    @staticmethod
    def get_all() -> List[Scenario]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM scenarios ORDER BY created_at DESC"
            ).fetchall()
        return [Scenario.from_row(r) for r in rows]

    @staticmethod
    def get_by_id(scenario_id: int) -> Optional[Scenario]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM scenarios WHERE id=?", (scenario_id,)
            ).fetchone()
        return Scenario.from_row(row) if row else None

    @staticmethod
    def create(name: str, hotkey: Optional[str] = None) -> Scenario:
        with get_connection() as conn:
            cur = conn.execute(
                "INSERT INTO scenarios (name, hotkey) VALUES (?, ?)",
                (name, hotkey),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM scenarios WHERE id=?", (cur.lastrowid,)
            ).fetchone()
        return Scenario.from_row(row)

    @staticmethod
    def update(scenario: Scenario) -> None:
        with get_connection() as conn:
            conn.execute(
                "UPDATE scenarios SET name=?, hotkey=? WHERE id=?",
                (scenario.name, scenario.hotkey, scenario.id),
            )
            conn.commit()

    @staticmethod
    def delete(scenario_id: int) -> None:
        with get_connection() as conn:
            conn.execute("DELETE FROM scenarios WHERE id=?", (scenario_id,))
            conn.commit()


class StepRepository:
    @staticmethod
    def get_by_scenario(scenario_id: int) -> List[Step]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM steps WHERE scenario_id=? ORDER BY order_num",
                (scenario_id,),
            ).fetchall()
        return [Step.from_row(r) for r in rows]

    @staticmethod
    def save_steps(scenario_id: int, steps: List[Step]) -> None:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM steps WHERE scenario_id=?", (scenario_id,)
            )
            for i, step in enumerate(steps):
                conn.execute(
                    """INSERT INTO steps
                       (scenario_id, order_num, type, params_json, delay_ms, anchor_path)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        scenario_id,
                        i,
                        step.type,
                        json.dumps(step.params, ensure_ascii=False),
                        step.delay_ms,
                        step.anchor_path,
                    ),
                )
            conn.commit()


class ScheduleRepository:
    @staticmethod
    def get_by_scenario(scenario_id: int):
        with get_connection() as conn:
            return conn.execute(
                "SELECT * FROM schedules WHERE scenario_id=?", (scenario_id,)
            ).fetchone()

    @staticmethod
    def upsert(scenario_id: int, schedule_type: str, schedule_value: str) -> None:
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO schedules (scenario_id, schedule_type, schedule_value)
                   VALUES (?, ?, ?)
                   ON CONFLICT(scenario_id) DO UPDATE SET
                       schedule_type=excluded.schedule_type,
                       schedule_value=excluded.schedule_value,
                       enabled=1""",
                (scenario_id, schedule_type, schedule_value),
            )
            conn.commit()

    @staticmethod
    def get_all_enabled():
        with get_connection() as conn:
            return conn.execute(
                "SELECT * FROM schedules WHERE enabled=1"
            ).fetchall()

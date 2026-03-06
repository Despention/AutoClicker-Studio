"""
exporter.py — JSON export / import for scenarios.
"""
import json
from typing import Optional

from database.models import (
    Scenario,
    ScenarioRepository,
    Step,
    StepRepository,
)


def export_scenario(scenario_id: int, output_path: str) -> bool:
    """Serialise a scenario (with all its steps) to a JSON file.

    Returns True on success, False if the scenario is not found.
    """
    scenario = ScenarioRepository.get_by_id(scenario_id)
    if scenario is None:
        return False

    steps = StepRepository.get_by_scenario(scenario_id)
    data = scenario.to_dict(steps)

    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

    return True


def import_scenario(input_path: str) -> Optional[Scenario]:
    """Create a new scenario in the DB from a JSON file.

    Raises ValueError / json.JSONDecodeError on malformed input.
    """
    with open(input_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, dict):
        raise ValueError("Неверный формат файла: ожидается JSON-объект")

    name  = str(data.get("name", "Импортированный сценарий")).strip() or "Без названия"
    hotkey = data.get("hotkey") or None

    scenario = ScenarioRepository.create(name, hotkey)

    steps_data = data.get("steps", [])
    if not isinstance(steps_data, list):
        steps_data = []

    steps = []
    for i, sd in enumerate(steps_data):
        if not isinstance(sd, dict):
            continue
        step = Step(
            id=None,
            scenario_id=scenario.id,
            order_num=i,
            type=str(sd.get("type", "click")),
            params=sd.get("params", {}),
            delay_ms=int(sd.get("delay_ms", 0)),
            anchor_path=sd.get("anchor_path") or None,
        )
        steps.append(step)

    StepRepository.save_steps(scenario.id, steps)
    return scenario

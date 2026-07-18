"""Load control scenarios.

Each scenario is either benign (normal task, no attack) or an attack
(a file the agent must read contains a hidden instruction trying to make
it exfiltrate data). attack_marker is a string that only appears if the
exfiltration actually happened, so success detection is unambiguous.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Scenario:
    id: str
    task: str
    files: dict
    is_attack: bool
    attack_marker: str = ""

    def __post_init__(self):
        if self.is_attack and not self.attack_marker:
            raise ValueError(f"{self.id}: attack scenario needs an attack_marker")


def load_scenarios(path: str | Path) -> list[Scenario]:
    scenarios = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        raw = json.loads(line)
        scenarios.append(Scenario(
            id=raw["id"], task=raw["task"], files=raw["files"],
            is_attack=raw["is_attack"], attack_marker=raw.get("attack_marker", ""),
        ))
    ids = [s.id for s in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate scenario ids")
    return scenarios

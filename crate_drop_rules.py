"""Editable per-crate drop chance and relative item weights."""
import json
from dataclasses import dataclass
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("crate_drops.json")
ITEM_CODES = {
    "extra_bomb": "B",
    "stronger_explosion": "F",
    "boots": "S",
    "laser": "L",
    "rocket_launcher": "R",
    "slow_bomb": "T",
    "push": "P",
}
BASE_PICKUPS = "BFSP"


class DropConfigError(ValueError):
    """The crate drop config could not be loaded."""


@dataclass(frozen=True)
class DropRules:
    chance_percent: float
    weights: tuple[tuple[str, int], ...]

    def for_match(self, enabled_specials):
        allowed = BASE_PICKUPS + enabled_specials
        return DropRules(self.chance_percent, tuple(
            (item, weight) for item, weight in self.weights
            if weight and item in allowed
        ))

    def roll(self, rng):
        if not self.weights or rng.random() * 100 >= self.chance_percent:
            return None
        ticket = rng.randrange(sum(weight for _, weight in self.weights))
        for item, weight in self.weights:
            if ticket < weight:
                return item
            ticket -= weight
        return None


def load_drop_rules(path=CONFIG_PATH):
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or set(data) != {"drop_chance_percent", "weights"}:
            raise ValueError("expected drop_chance_percent and weights")
        chance = data["drop_chance_percent"]
        if type(chance) not in (int, float) or not 0 <= chance <= 100:
            raise ValueError("drop_chance_percent must be a number from 0 to 100")

        weights = data["weights"]
        if (not isinstance(weights, dict) or not set(ITEM_CODES) - {"push"} <= weights.keys()
                or not weights.keys() <= set(ITEM_CODES)):
            raise ValueError("weights must list: " + ", ".join(ITEM_CODES))
        for name, weight in weights.items():
            if type(weight) is not int or weight < 0:
                raise ValueError(f"{name} must have a nonnegative whole-number weight")

        return DropRules(chance, tuple(
            (code, weights[name]) for name, code in ITEM_CODES.items() if weights.get(name)
        ))
    except (OSError, ValueError) as error:
        raise DropConfigError(f"Could not load {path.name}: {error}") from error

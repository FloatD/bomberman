import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import Mock, patch

from blast_arena import Arena
from crate_drop_rules import DropConfigError, DropRules, load_drop_rules


class CrateDropTests(unittest.TestCase):
    def test_default_chance_and_exact_weight_buckets(self):
        rules = load_drop_rules()
        self.assertEqual(rules.chance_percent, 90)
        counts = Counter(rules.roll(Mock(random=lambda: .8999, randrange=lambda _: i))
                         for i in range(54))
        self.assertEqual(counts, {"B": 10, "F": 10, "S": 10, "L": 4, "R": 4, "T": 10, "P": 6})
        rng = Mock()
        rng.random.return_value = .90
        self.assertIsNone(rules.roll(rng))
        rng.randrange.assert_not_called()

    def test_destroyed_crate_uses_only_eligible_weights(self):
        arena = Arena(weapons=False, slow_bombs=True, seed=10)
        cell = next(iter(arena.crates))
        with patch.object(arena.rng, "random", return_value=.8999), \
             patch.object(arena.rng, "randrange", return_value=39) as weighted_roll:
            arena.destroy_crate(cell)
        weighted_roll.assert_called_once_with(46)
        self.assertEqual(arena.items[cell], "T")
        self.assertNotIn(cell, arena.crates)

    def test_no_drop_if_all_weights_are_zero_or_disabled_or_chance_zero(self):
        rng = random.Random(1)
        for rules in (DropRules(100, (("L", 5),)).for_match(""),
                      DropRules(100, (("B", 0),)).for_match("LRT"),
                      DropRules(0, (("B", 10),)).for_match("LRT")):
            self.assertIsNone(rules.roll(rng))

    def test_load_changed_file_with_zero_weights_and_decimal_chance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crate_drops.json"
            path.write_text(json.dumps({
                "drop_chance_percent": 42.5,
                "weights": {
                    "extra_bomb": 0, "stronger_explosion": 0, "boots": 0,
                    "laser": 0, "rocket_launcher": 0, "slow_bomb": 5,
                },
            }))
            rules = load_drop_rules(path)
        self.assertEqual(rules.chance_percent, 42.5)
        self.assertEqual(rules.weights, (("T", 5),))

    def test_invalid_config_reports_bad_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "crate_drops.json"
            path.write_text('{"drop_chance_percent": 101, "weights": {}}')
            with self.assertRaisesRegex(DropConfigError, r"crate_drops.json: drop_chance_percent"):
                load_drop_rules(path)
            path.write_text(json.dumps({
                "drop_chance_percent": 90,
                "weights": {
                    "extra_bomb": 0, "stronger_explosion": 0, "boots": 0,
                    "laser": -3, "rocket_launcher": 0, "slow_bomb": 5,
                },
            }))
            with self.assertRaisesRegex(DropConfigError, "laser must have"):
                load_drop_rules(path)

import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

from blast_arena import RogueArena
from rogue_run import BROODMOTHER_HOVER, DIRECTIONS, FIRST_GATE, SEGMENT_ROWS


class DepthWorldTests(unittest.TestCase):
    def test_seeded_segments_have_three_traversable_lanes_and_blast_gates(self):
        layouts = set()
        for seed in range(20):
            a = RogueArena(seed=seed)
            b = RogueArena(seed=seed)
            self.assertEqual((a.crates, a.walls), (b.crates, b.walls))
            a.camera_top = -96
            a.extend_map()
            blockers = a.crates | a.walls
            signatures = []
            for segment in range(12):
                south_y = -(FIRST_GATE + segment * SEGMENT_ROWS)
                north_y = south_y - SEGMENT_ROWS
                south, north = a.gate_lanes(segment), a.gate_lanes(segment + 1)
                signatures.append(north)
                self.assertTrue(all((x, south_y) in blockers for x in range(a.cols)))
                self.assertGreater(sum((x, south_y) in a.crates for x in range(a.cols)), 12)
                for low, high, sx, nx in zip((1, 9, 19), (9, 19, 27), south, north):
                    self.assertIn((sx, south_y), a.crates)
                    self.assertIn((nx, north_y), a.crates)
                    start, goal = (sx, south_y - 1), (nx, north_y + 1)
                    self.assertNotIn(start, blockers)
                    seen, visit = {start}, [start]
                    while visit:
                        x, y = visit.pop()
                        for dx, dy in DIRECTIONS:
                            nxt = (x + dx, y + dy)
                            if (low <= nxt[0] <= high and north_y < nxt[1] < south_y
                                    and nxt not in blockers and nxt not in seen):
                                seen.add(nxt)
                                visit.append(nxt)
                    self.assertIn(goal, seen, (seed, segment, sx, nx))
            self.assertGreater(len({doors[1] for doors in signatures}), 1)
            layouts.add(tuple(signatures))
        self.assertEqual(len(layouts), 20)

    def test_broodmother_enters_then_hovers_at_top_while_minions_spawn(self):
        a = RogueArena(seed=7)
        a.crates.clear()
        a.walls = {(x, y) for x, y in a.walls if x in (0, a.cols - 1)}
        cues = []
        a.sound = lambda name, pan: cues.append(name)
        self.assertTrue(a.spawn_from_top("broodkeeper"))
        boss = a.enemies[0]
        self.assertLess(boss.y, a.camera_top)
        boss_x = boss.x
        p = a.players[0]
        p.x = 2 if boss_x > 14 else 26
        for frame in range(260):
            a.camera_top -= .0725
            a.extend_map()
            a.cull_behind()
            p.y = a.camera_top + 9
            a.update_enemies(.05)
            self.assertIn(boss, a.enemies)
            self.assertEqual(boss.x, boss_x)
            self.assertLessEqual(boss.y, a.camera_top + BROODMOTHER_HOVER + 1e-8)
            if frame > 60:
                self.assertAlmostEqual(boss.y, a.camera_top + BROODMOTHER_HOVER)
        self.assertIn("charge", cues)
        self.assertIn("summon", cues)
        runners = [e for e in a.enemies if e.summoned]
        self.assertTrue(runners)
        self.assertTrue(all(e.kind == "crawler" and e.speed_boost >= 1.6 for e in runners))
        self.assertTrue(all(a.in_bounds(e.pos) and e.pos not in a.crates | a.walls for e in runners))

    def test_summoned_runner_stops_at_wall_or_crate_without_phasing(self):
        for terrain in ("walls", "crates"):
            with self.subTest(terrain=terrain):
                a = RogueArena(seed=4)
                row = -1
                a.crates.clear()
                a.walls = {(x, y) for x, y in a.walls if x in (0, a.cols - 1)}
                a.walls.update((x, y) for y in (row - 1, row + 1) for x in range(a.cols))
                p = a.players[0]
                p.x, p.y = (7, row)
                runner = a.spawn_enemy("crawler", (3, row), summoned=True)
                obstruction = (5, row)
                getattr(a, terrain).add(obstruction)
                for _ in range(45):
                    a.update_enemies(.05)
                    self.assertLess(runner.x, 4.5)
                self.assertEqual(runner.pos, (4, row))
                getattr(a, terrain).remove(obstruction)
                for _ in range(30):
                    a.update_enemies(.05)
                self.assertGreater(runner.x, 5)

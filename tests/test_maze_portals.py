import os
import unittest
from collections import deque

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Arena, DIRS, Game, PORTAL_STAND, SPAWNS


class MazePortalTests(unittest.TestCase):
    def test_seeded_mazes_vary_and_every_corner_has_a_safe_approach(self):
        generated = set()
        for seed in range(48):
            with self.subTest(seed=seed):
                arena = Arena(map_type="maze_portals", seed=seed)
                repeat = Arena(map_type="maze_portals", seed=seed)
                plain = Arena(map_type="random", seed=seed)
                self.assertEqual(arena.walls, plain.walls)
                self.assertEqual(arena.portals, repeat.portals)
                self.assertTrue(arena.crates <= plain.crates)
                self.assertEqual(len(arena.portals), 4)
                self.assertEqual(sorted(arena.portal_marks.values()), [1, 1, 2, 2])
                generated.add(frozenset(arena.portals))
                for start, end in arena.portals.items():
                    self.assertNotEqual(start, end)
                    self.assertEqual(arena.portals[end], start)
                    self.assertEqual(arena.portal_marks[end], arena.portal_marks[start])
                    self.assertTrue(arena.walkable(start))
                nearest = []
                for spawn in SPAWNS:
                    reached = {spawn}
                    queue = deque([(spawn, 0)])
                    while queue:
                        cell, depth = queue.popleft()
                        if cell in arena.portals:
                            nearest.append(cell)
                            self.assertIn(depth, range(3, 6))
                            break
                        if depth < 5:
                            for dx, dy in DIRS:
                                nxt = (cell[0] + dx, cell[1] + dy)
                                if nxt not in reached and arena.walkable(nxt):
                                    reached.add(nxt)
                                    queue.append((nxt, depth + 1))
                self.assertEqual(len(set(nearest)), 4)
                self.assertEqual(arena.portals[nearest[0]], nearest[1])
                self.assertEqual(arena.portals[nearest[2]], nearest[3])
        self.assertGreater(len(generated), 24)

    def test_match_setup_launches_the_combined_map_and_portals_work(self):
        g = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()
        for key in (pg.K_SPACE, pg.K_RETURN, pg.K_RIGHT, pg.K_RIGHT, pg.K_RIGHT, pg.K_RETURN):
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
            g.events()
        self.assertEqual(g.arena.map_type, "maze_portals")
        entry, exit_ = next(iter(g.arena.portals.items()))
        player = g.arena.players[0]
        player.x, player.y = entry
        g.update(PORTAL_STAND)
        self.assertEqual(player.pos, exit_)
        g.update(PORTAL_STAND)
        self.assertEqual(player.pos, exit_)
        g.draw()

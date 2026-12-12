import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from blast_arena import Bomb, RogueArena
from rogue_class_abilities import (
    SEEK_STEP, THROW_RANGE, THROW_STEP, advance_class_bombs, arm_class_bomb, try_shove,
)


class ClassBombTests(unittest.TestCase):
    def setUp(self):
        self.arena = RogueArena(seats=(0, 1), seed=42, difficulty="easy")
        self.arena.crates.clear()
        self.arena.walls = {cell for cell in self.arena.walls
                            if cell[0] in (0, self.arena.cols - 1)}
        self.arena.spawn_clock = 100
        self.player = self.arena.players[0]
        self.player.x, self.player.y = (8, 0)
        self.player.facing = (1, 0)
        self.arena.players[1].x, self.arena.players[1].y = (22, 0)

    def plant(self, skill, **kwargs):
        self.player.rogue_class = skill
        bomb = Bomb(self.player.pos, self.player.number, 2, **kwargs)
        self.arena.bombs.append(bomb)
        arm_class_bomb(self.arena, self.player, bomb)
        return bomb

    def test_ranger_throws_visibly_to_exact_range_and_retains_power(self):
        bomb = self.plant("ranged")
        self.assertEqual(bomb.rogue_motion, "throw")
        self.assertEqual(bomb.rogue_direction, (1, 0))
        for step in range(1, THROW_RANGE + 1):
            advance_class_bombs(self.arena, THROW_STEP)
            self.assertEqual(bomb.pos, (8 + step, 0))
            self.assertEqual(bomb.fuse, 2.5 if step < THROW_RANGE else 0)
        self.arena.update(.01)
        self.assertFalse(self.arena.bombs)
        self.assertEqual(self.arena.blast_visuals[0][0], (15, 0))
        self.assertIn((17, 0), self.arena.fire)
        self.assertEqual(self.arena.fire_owner[(17, 0)], self.player.number)

    def test_ranger_hits_a_crate_without_throwing_through_it(self):
        self.arena.crates.add((11, 0))
        bomb = self.plant("ranged")
        advance_class_bombs(self.arena, THROW_STEP * THROW_RANGE)
        self.assertEqual((bomb.pos, bomb.fuse), ((10, 0), 0))
        self.arena.update(.01)
        self.assertNotIn((11, 0), self.arena.crates)
        self.assertNotIn((12, 0), self.arena.fire)

    def test_ranger_at_point_blank_leaves_a_normal_timed_bomb(self):
        self.arena.walls.add((9, 0))
        bomb = self.plant("ranged")
        advance_class_bombs(self.arena, .9)
        self.assertIsNone(getattr(bomb, "rogue_motion", None))
        self.assertEqual((bomb.pos, bomb.fuse), ((8, 0), 2.5))

    def test_class_bombs_do_not_move_with_expired_fuse_or_fire(self):
        bomb = self.plant("ranged", fuse=THROW_STEP * .5)
        advance_class_bombs(self.arena, 1.0)
        self.assertEqual(bomb.pos, (8, 0))
        bomb.fuse = 2.5
        self.arena.fire[bomb.pos] = .3
        advance_class_bombs(self.arena, .3)
        self.assertEqual(bomb.pos, (8, 0))

    def test_seeker_routes_around_obstructions_to_nearest_enemy(self):
        self.arena.walls.add((9, 0))
        self.arena.crates.add((10, 0))
        near = self.arena.spawn_enemy("crawler", (11, 0))
        far = self.arena.spawn_enemy("crawler", (1, 1))
        bomb = self.plant("seeker")
        self.assertEqual(bomb.rogue_motion, "seek")
        for _ in range(5):
            advance_class_bombs(self.arena, SEEK_STEP)
            self.assertNotIn(bomb.pos, self.arena.walls | self.arena.crates)
        self.assertEqual((bomb.pos, bomb.fuse), (near.pos, 0))
        self.arena.update(.01)
        self.assertEqual(near.hp, 0)
        self.assertEqual(far.hp, 1)

    def test_seeker_without_a_path_or_aiming_at_a_crate_stays_usable(self):
        self.arena.spawn_enemy("crawler", (11, 0))
        self.arena.walls.update(((8, -1), (8, 1), (7, 0), (9, 0)))
        bomb = self.plant("seeker")
        self.assertIsNone(getattr(bomb, "rogue_motion", None))
        self.arena.walls.difference_update(((8, -1), (8, 1), (7, 0), (9, 0)))
        self.arena.bombs.clear()
        self.arena.crates.add((9, 0))
        bomb = self.plant("seeker", fuse=.01)
        self.assertIsNone(getattr(bomb, "rogue_motion", None))
        self.arena.update(.02)
        self.assertNotIn((9, 0), self.arena.crates)

    def test_slow_traps_are_not_moved_by_class(self):
        self.arena.spawn_enemy("crawler", (11, 0))
        for skill in ("seeker", "ranged"):
            with self.subTest(skill=skill):
                bomb = self.plant(skill, slow=True)
                advance_class_bombs(self.arena, .9)
                self.assertIsNone(getattr(bomb, "rogue_motion", None))
                self.assertEqual(bomb.pos, self.player.pos)


class PusherClassTests(unittest.TestCase):
    def setUp(self):
        self.arena = RogueArena(seats=(0, 1), seed=3, difficulty="easy")
        self.arena.crates.clear()
        self.arena.walls = {cell for cell in self.arena.walls
                            if cell[0] in (0, self.arena.cols - 1)}
        self.arena.spawn_clock = 100
        self.p = self.arena.players[0]
        self.p.x, self.p.y = (8.20, 0)
        self.p.rogue_class, self.p.can_push = "pusher", True
        self.arena.players[1].x, self.arena.players[1].y = (24, 0)

    def shove(self):
        return try_shove(self.arena, self.p, (1, 0), self.p.x + .05, self.p.y)

    def test_shoves_one_interior_wall_to_the_next_clear_tile(self):
        self.arena.walls.add((9, 0))
        self.assertTrue(self.shove())
        self.assertNotIn((9, 0), self.arena.walls)
        self.assertIn((10, 0), self.arena.walls)
        self.assertFalse(self.shove())

    def test_does_not_move_rail_or_wall_into_a_player_crate_or_pickup(self):
        self.arena.walls.add((9, 0))
        other = self.arena.players[1]
        other.x = 10.51  # body touches the destination even from the next tile
        self.assertFalse(self.shove())
        other.x = 24
        self.arena.crates.add((10, 0))
        self.assertFalse(self.shove())
        self.arena.crates.clear()
        self.arena.items[(10, 0)] = "B"
        self.assertFalse(self.shove())
        self.p.x = self.arena.cols - 2 + .20
        self.assertFalse(self.shove())
        self.assertIn((self.arena.cols - 1, 0), self.arena.walls)

    def test_kick_inherits_impact_behavior_and_stops_prior_class_motion(self):
        self.arena.crates.add((12, 0))
        bomb = Bomb((9, 0), self.p.number, 2)
        bomb.rogue_motion = "throw"
        self.arena.bombs.append(bomb)
        self.assertTrue(self.shove())
        self.assertEqual(bomb.pos, (10, 0))
        self.assertIsNone(bomb.rogue_motion)
        self.assertEqual(bomb.slide_direction, (1, 0))
        self.arena.update(.23)
        self.assertFalse(self.arena.bombs)
        self.assertNotIn((12, 0), self.arena.crates)

    def test_does_not_shove_slow_traps_or_activate_for_other_classes(self):
        self.arena.bombs.append(Bomb((9, 0), self.p.number, 2, slow=True))
        self.assertFalse(self.shove())
        self.arena.bombs.clear()
        self.arena.walls.add((9, 0))
        self.p.rogue_class = "knight"
        self.assertFalse(self.shove())

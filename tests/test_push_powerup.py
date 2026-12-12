import os
import unittest
from collections import defaultdict
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Arena, Bomb, Game, PUSH_STEP
from crate_drop_rules import DropRules


class PushPowerupTests(unittest.TestCase):
    def setUp(self):
        rules = DropRules(100, (("P", 6),))
        self.arena = Arena(humans=4, map_type="portal", seed=4, drop_rules=rules)
        self.arena.crates.clear()
        self.player = self.arena.players[0]

    def grant_push(self):
        self.arena.items[self.player.pos] = "P"
        self.arena.collect_item(self.player)

    def test_permanent_unlock_leaves_repeat_for_other_player_and_stops_owner_drops(self):
        a, p = self.arena, self.player
        first_crate, second_crate, third_crate = ((2, 1), (4, 1), (5, 1))
        a.crates.update((first_crate, second_crate, third_crate))
        a.destroy_crate(first_crate, p.number)
        self.assertEqual(a.items[first_crate], "P")
        p.x, p.y = first_crate
        a.collect_item(p)
        self.assertTrue(p.can_push)
        self.assertNotIn(first_crate, a.items)
        a.destroy_crate(second_crate, p.number)
        self.assertNotIn(second_crate, a.items)
        other = a.players[1]
        a.destroy_crate(third_crate, other.number)
        self.assertEqual(a.items[third_crate], "P")
        p.x, p.y = third_crate
        a.collect_item(p)
        self.assertEqual(a.items[third_crate], "P")
        other.x, other.y = third_crate
        a.collect_item(other)
        self.assertTrue(other.can_push)
        self.assertNotIn(third_crate, a.items)
        self.assertFalse(Arena().players[0].can_push)

    def test_no_kick_without_pickup_or_into_an_immediately_blocked_tile(self):
        a, p = self.arena, self.player
        bomb = Bomb((2, 1), 0, 1)
        a.bombs.append(bomb)
        a.move(p, (1, 0), .1)
        self.assertEqual((p.pos, bomb.pos), ((1, 1), (2, 1)))
        self.grant_push()
        a.crates.add((3, 1))
        a.update(.2, {p.number: (1, 0)})
        self.assertEqual((p.pos, bomb.pos), ((1, 1), (2, 1)))
        self.assertIsNone(bomb.slide_direction)
        self.assertNotIn((2, 1), a.fire)

    def test_slides_through_portal_and_explodes_against_crate(self):
        a, p = self.arena, self.player
        self.grant_push()
        bomb = Bomb((2, 1), 2, 1)
        a.bombs.append(bomb)
        a.crates.add((6, 1))
        a.move(p, (1, 0), .05)
        # Tile 3,1 is a Portal Works pad, but neither item nor projectile warps.
        self.assertIn(bomb.pos, a.portals)
        self.assertEqual(bomb.pos, (3, 1))
        self.assertEqual((bomb.owner, bomb.power, bomb.fuse), (2, 1, 2.5))
        a.update(PUSH_STEP)
        self.assertEqual(bomb.pos, (4, 1))
        self.assertAlmostEqual(bomb.fuse, 2.5 - PUSH_STEP)
        a.update(2 * PUSH_STEP + .001)
        self.assertNotIn(bomb, a.bombs)
        self.assertEqual(a.blast_visuals[0][0], (5, 1))
        self.assertNotIn((6, 1), a.crates)
        self.assertEqual(a.fire_owner[(5, 1)], 2)
        self.assertTrue(p.can_push)

    def test_contact_with_player_and_with_bomb_detonates(self):
        a, p = self.arena, self.player
        self.grant_push()
        a.players[1].x, a.players[1].y = (5, 1)
        a.bombs.extend([Bomb((2, 1), 0, 1), Bomb((4, 1), 2, 1)])
        a.move(p, (1, 0), .05)
        a.update(PUSH_STEP + .001)
        self.assertFalse(a.bombs)  # second bomb is triggered by the impact blast
        self.assertFalse(a.players[1].alive)

        a = Arena(humans=4, map_type="portal")
        a.crates.clear()
        p = a.players[0]
        p.can_push = True
        a.players[1].x, a.players[1].y = (5, 1)
        a.bombs.append(Bomb((2, 1), 0, 1))
        a.move(p, (1, 0), .05)
        a.update(2 * PUSH_STEP + .001)
        self.assertFalse(a.bombs)
        self.assertFalse(a.players[1].alive)
        self.assertEqual(a.blast_visuals[0][0], (4, 1))

    def test_wall_contact_and_fuse_mid_slide(self):
        a, p = self.arena, self.player
        self.grant_push()
        a.walls.add((6, 1))
        a.bombs.append(Bomb((2, 1), 0, 1))
        a.move(p, (1, 0), .05)
        a.update(3 * PUSH_STEP + .001)
        self.assertEqual(a.blast_visuals[0][0], (5, 1))
        self.assertNotIn((6, 1), a.fire)
        self.setUp()
        a, p = self.arena, self.player
        self.grant_push()
        a.bombs.append(Bomb((2, 1), 0, 1, fuse=.9 * PUSH_STEP))
        a.move(p, (1, 0), .05)
        a.update(4 * PUSH_STEP)
        self.assertEqual(a.blast_visuals[0][0], (3, 1))

    def test_slow_trap_does_not_get_kicked_by_walking_into_it(self):
        a, p = self.arena, self.player
        self.grant_push()
        a.bombs.append(Bomb((2, 1), 1, 1, slow=True))
        a.update(.33, {p.number: (1, 0)})
        self.assertEqual(p.pos, (2, 1))
        self.assertIn((2, 1), a.slow_blast)
        self.assertGreater(p.slow_timer, 0)

    def test_same_movement_controls_push_keyboard_and_controller(self):
        g = Game()
        self.addCleanup(pg.quit)
        g.state = "play"
        g.arena = self.arena
        self.grant_push()
        for device in ("keyboard", 0):
            with self.subTest(device=device):
                self.player.x, self.player.y = (1, 1)
                self.player.move_target = None
                bomb = Bomb((2, 1), 0, 1)
                g.arena.bombs = [bomb]
                g.claims = [device, None, None, None]
                keys = defaultdict(bool, {pg.K_d: device == "keyboard"})
                with patch.object(pg.key, "get_pressed", return_value=keys), \
                     patch.object(g.pads, "direction", return_value=(1, 0)):
                    g.update(.05)
                    g.draw()
                self.assertEqual(bomb.pos, (3, 1))

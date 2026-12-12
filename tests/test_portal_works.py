import os
import unittest
from collections import defaultdict, deque
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import (
    COLS, DIRS, PORTAL_HOLD, PORTAL_STAND, PORTAL_WORKS, ROWS, SPAWNS,
    Arena, Bomb, Game, Rocket,
)

ENTRY, EXIT = (3, 1), (13, 13)


class PortalArenaTests(unittest.TestCase):
    def setUp(self):
        self.arena = Arena(humans=4, map_type="portal", seed=1)
        self.player = self.arena.players[0]

    def move_player_to(self, cell):
        self.player.x, self.player.y = cell
        self.player.move_target = None

    def test_symmetric_layout_and_equal_spawn_access(self):
        a = self.arena
        self.assertEqual(len(PORTAL_WORKS), ROWS)
        self.assertTrue(all(len(row) == COLS for row in PORTAL_WORKS))
        self.assertEqual(a.portals, {ENTRY: EXIT, EXIT: ENTRY, (13, 1): (3, 13), (3, 13): (13, 1)})
        for tiles in (a.walls, a.crates):
            self.assertEqual(tiles, {(COLS - 1 - x, y) for x, y in tiles})
            self.assertEqual(tiles, {(x, ROWS - 1 - y) for x, y in tiles})
        for x, y in SPAWNS:
            dx = 1 if x == 1 else -1
            self.assertTrue(all(a.walkable((x + offset * dx, y)) for offset in range(3)))
            self.assertIn((x + 2 * dx, y), a.portals)

        # A map should still be fully traversable after clearing the crates.
        walkable = {(x, y) for y in range(ROWS) for x in range(COLS)} - a.walls
        seen = {SPAWNS[0]}
        queue = deque(seen)
        while queue:
            x, y = queue.popleft()
            for dx, dy in DIRS:
                nxt = (x + dx, y + dy)
                if nxt in walkable and nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        self.assertEqual(seen, walkable)
        self.assertFalse(Arena(map_type="normal").portals)
        self.assertFalse(Arena(map_type="random").portals)

    def test_walking_does_not_trigger_and_hold_cannot_bounce(self):
        a, p = self.arena, self.player
        a.update(1.0, {0: (1, 0)})
        self.assertEqual(p.pos, ENTRY)
        for _ in range(17):
            a.update(1 / 60, portal_holds={0})
        self.assertEqual(p.pos, ENTRY)
        a.update(1 / 60, portal_holds={0})
        self.assertEqual(p.pos, EXIT)
        self.assertEqual(set(a.portal_flashes), {ENTRY, EXIT})
        a.update(PORTAL_HOLD, portal_holds={0})
        self.assertEqual(p.pos, EXIT)
        a.update(1 / 60)
        a.update(PORTAL_HOLD, portal_holds={0})
        self.assertEqual(p.pos, ENTRY)

    def test_standing_activates_without_input_and_does_not_send_you_back(self):
        a, p = self.arena, self.player
        a.update(1.0, {0: (1, 0)})
        a.update(PORTAL_STAND - .05)
        self.assertEqual(p.pos, ENTRY)
        a.update(.05)
        self.assertEqual(p.pos, EXIT)
        a.update(PORTAL_STAND)
        self.assertEqual(p.pos, EXIT)
        a.update(.5, {0: (1, 0)})
        self.assertEqual(p.pos, (14, 13))
        a.update(.5, {0: (-1, 0)})
        self.assertEqual(p.pos, EXIT)
        a.update(PORTAL_STAND)
        self.assertEqual(p.pos, ENTRY)

    def test_walking_through_a_pad_does_not_automatically_teleport(self):
        a, p = self.arena, self.player
        for _ in range(90):
            a.update(1 / 60, {0: (1, 0)})
        self.assertEqual(p.pos, (4, 1))
        self.assertFalse(a.portal_flashes)

    def test_held_interact_works_even_with_direction_into_a_wall(self):
        a, p = self.arena, self.player
        self.move_player_to(ENTRY)
        for _ in range(18):
            a.update(1 / 60, {0: (0, -1)}, portal_holds={0})
        self.assertEqual(p.pos, EXIT)
        self.assertIsNone(p.move_target)

    def test_other_players_do_not_block_the_exit(self):
        a, p = self.arena, self.player
        self.move_player_to(ENTRY)
        other = a.players[1]
        other.x, other.y = EXIT
        other.portal_arrival = EXIT
        a.update(PORTAL_STAND)
        self.assertEqual(p.pos, EXIT)
        self.assertEqual(other.pos, EXIT)

    def test_blocked_exits_do_not_build_charge(self):
        a, p = self.arena, self.player
        self.move_player_to(ENTRY)
        a.bombs.append(Bomb(EXIT, 1, 1))
        a.update(PORTAL_HOLD, portal_holds={0})
        self.assertEqual(p.portal_charge, 0)
        self.assertTrue(p.portal_blocked)
        a.bombs.clear()
        a.fire[EXIT] = 1
        a.update(PORTAL_HOLD, portal_holds={0})
        self.assertEqual(p.pos, ENTRY)
        self.assertTrue(p.alive)
        a.fire.clear()
        a.update(PORTAL_HOLD, portal_holds={0})
        self.assertEqual(p.pos, EXIT)
        self.assertFalse(p.portal_blocked)

    def test_teleport_keeps_bombs_in_place_and_triggers_an_exit_slow_trap(self):
        a, p = self.arena, self.player
        self.move_player_to(ENTRY)
        self.assertTrue(a.place(p))
        a.bombs.append(Bomb(EXIT, 1, 1, slow=True))
        a.items[EXIT] = "S"
        a.update(PORTAL_HOLD, portal_holds={0})
        self.assertEqual(p.pos, EXIT)
        self.assertEqual(p.speed, 1)
        self.assertEqual(p.slow_timer, 5)
        self.assertEqual([(b.pos, b.slow) for b in a.bombs], [(ENTRY, False)])
        self.assertNotIn(EXIT, a.rays(ENTRY, 8))

    def test_rocket_collision_does_not_treat_a_jump_as_a_board_crossing(self):
        a, p = self.arena, self.player
        self.move_player_to(ENTRY)
        a.update(PORTAL_HOLD - .05, portal_holds={0})
        a.rockets.append(Rocket((8, 7), (1, 0), owner=2))
        a.update(.05, portal_holds={0})
        self.assertEqual(p.pos, EXIT)
        self.assertTrue(p.alive)
        self.assertEqual(len(a.rockets), 1)

    def test_easy_bot_takes_a_safe_shortcut_but_not_into_predicted_fire(self):
        a, p = self.arena, self.player
        a.npc_difficulty = "easy"
        self.move_player_to(ENTRY)
        p.human = False
        a.crates = {(12, 12)}
        a.bombs.append(Bomb((12, 13), 1, 1))
        self.assertFalse(a.bot_wants_portal(p))
        a.bombs.clear()
        self.assertTrue(a.bot_wants_portal(p))
        for _ in range(6):
            a.update(.05)
        self.assertEqual(p.pos, EXIT)
        self.assertTrue(p.alive)


class PortalControlsTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

    def key(self, key):
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
        self.game.events()

    def test_keyboard_selects_map_and_uses_e(self):
        g = self.game
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RIGHT)
        g.draw()
        self.assertEqual(g.map_type, "portal")
        self.key(pg.K_RETURN)
        self.assertEqual(g.state, "play")
        p = g.arena.players[0]
        with patch.object(pg.key, "get_pressed", return_value=defaultdict(bool, {pg.K_d: True})):
            for _ in range(60):
                g.update(1 / 60)
        self.assertEqual(p.pos, ENTRY)
        with patch.object(pg.key, "get_pressed", return_value=defaultdict(bool, {pg.K_e: True})):
            for _ in range(18):
                g.update(1 / 60)
        self.assertEqual(p.pos, EXIT)
        g.draw()

    def test_keyboard_player_can_walk_onto_portal_and_stop_without_pressing_e(self):
        g = self.game
        for key in (pg.K_SPACE, pg.K_RETURN, pg.K_RIGHT, pg.K_RIGHT, pg.K_RETURN):
            self.key(key)
        p = g.arena.players[0]
        with patch.object(pg.key, "get_pressed", return_value=defaultdict(bool, {pg.K_d: True})):
            for _ in range(60):
                g.update(1 / 60)
        self.assertEqual(p.pos, ENTRY)
        with patch.object(pg.key, "get_pressed", return_value=defaultdict(bool)):
            for _ in range(27):
                g.update(1 / 60)
        self.assertEqual(p.pos, EXIT)
        g.draw()

    def test_standard_and_raw_controller_right_bumper(self):
        g = self.game
        keys = defaultdict(bool)
        for standard in (True, False):
            with self.subTest(standard=standard):
                pad = Mock()
                joy = Mock()
                joy.get_numbuttons.return_value = 8
                joy.get_button.side_effect = lambda button: button == 5
                pad.get_button.side_effect = lambda button: button == pg.CONTROLLER_BUTTON_RIGHTSHOULDER
                g.pads.slots[2] = {"id": 31, "pad": pad if standard else None, "joy": joy}
                g.claims = [2, None, None, None]
                g.map_type = "portal"
                g.start()
                p = g.arena.players[0]
                p.x, p.y = ENTRY
                with patch.object(g.pads, "direction", return_value=(0, 0)), \
                        patch.object(pg.key, "get_pressed", return_value=keys):
                    for _ in range(18):
                        g.update(1 / 60)
                self.assertEqual(p.pos, EXIT)


if __name__ == "__main__":
    unittest.main()

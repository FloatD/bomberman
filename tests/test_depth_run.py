import os
from collections import defaultdict
import math
import unittest
from unittest.mock import Mock, patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Arena, Game, HEIGHT, RogueArena, WIDTH
from rogue_run import BOMB_FUSE, Enemy, FIRST_BOSS, FIRST_GATE, MAX_LEVEL, PILOT_RADIUS, START_SCROLL, distance


class DepthRunTests(unittest.TestCase):
    def open_room(self):
        a = RogueArena(seats=(0, 3), seed=13)
        a.crates.clear()
        a.walls = {(x, y) for x, y in a.walls if x in (0, a.cols - 1)}
        a.spawn_clock = math.inf
        return a

    def test_seeded_layout_is_box_dense_and_gates_span_the_entire_screen(self):
        for seed in range(12):
            with self.subTest(seed=seed):
                a = RogueArena(seed=seed)
                b = RogueArena(seed=seed)
                self.assertEqual(a.walls, b.walls)
                self.assertEqual(a.crates, b.crates)
                visible = [c for c in a.crates if a.camera_top <= c[1] < a.bottom]
                self.assertGreater(len(visible), 86)
                self.assertEqual(a.players[0].pos, (a.cols//2, 0))
                for row in a.gates:
                    self.assertTrue(all((x, row) in a.walls | a.crates for x in range(a.cols)))
                    self.assertIn((a.cols//2, row), a.crates)
                    self.assertNotIn((a.cols//2, row+1), a.walls | a.crates)
                    self.assertNotIn((a.cols//2, row-1), a.walls | a.crates)
                c = RogueArena(seed=seed+1)
                self.assertNotEqual(a.crates, c.crates)

    def test_cardinal_diagonal_partial_stick_and_instant_reversal(self):
        a = self.open_room()
        p = a.players[0]
        p.x, p.y = 14., 0.
        a.move(p, (1, -1), .1)
        self.assertAlmostEqual(p.x-14, -p.y)
        self.assertAlmostEqual(math.hypot(p.x-14, p.y), .31)
        self.assertIsNone(p.move_target)
        a.move(p, (-1, 1), .1)
        self.assertAlmostEqual(p.x, 14)
        self.assertAlmostEqual(p.y, 0)
        a.move(p, (.5, 0), .1)
        self.assertAlmostEqual(p.x, 14.155)

    def test_gate_requires_blast_and_player_circle_slides_along_boxes(self):
        a = RogueArena(seed=4)
        a.spawn_clock = math.inf
        p = a.players[0]
        x, y = p.pos[0], -FIRST_GATE
        a.move(p, (0, -1), 2)
        self.assertEqual(p.pos, (x, y+1))
        self.assertGreaterEqual(p.y+1e-5, y + .5 + PILOT_RADIUS)
        a.move(p, (.3, -.8), .15)
        self.assertGreater(p.x, x)
        self.assertGreaterEqual(p.y+1e-5, y + .5 + PILOT_RADIUS)
        cue = []
        a.sound = lambda name, pan: cue.append(name)
        self.assertTrue(a.use_ability(p))
        self.assertEqual(a.bombs[0].fuse, BOMB_FUSE)
        a.move(p, (0, 1), .7)
        safe_y = p.y
        self.assertGreater(safe_y, y + 2.5)
        for _ in range(165):
            a.update(1 / 60)
        self.assertNotIn((x, y), a.crates)
        self.assertEqual(p.hp, 3)
        self.assertEqual(cue, ["plant", "fuse", "blast"])
        p.x = float(x)
        a.move(p, (0, -1), 1.4)
        self.assertLess(p.y, y)
        self.assertEqual(p.hp, 3)

    def test_bomb_can_be_left_but_not_walked_through_before_explosion(self):
        a = self.open_room()
        p = a.players[0]
        p.x, p.y = 14., 0.
        a.place(p)
        a.move(p, (0, 1), .45)
        self.assertGreater(p.y, 1)
        a.move(p, (0, -1), .45)
        self.assertLess(p.y, 1)
        self.assertGreaterEqual(p.y, .5 + PILOT_RADIUS - 1e-5)

    def test_scrolling_moves_terrain_down_and_catches_idle_pilots(self):
        a = self.open_room()
        old_top = a.camera_top
        old_y = a.players[0].y
        a.update(1/60)
        self.assertLess(a.camera_top, old_top)
        self.assertEqual(a.players[0].y, old_y)
        for _ in range(35 * 60):
            a.update(1/60)
            if a.finished:
                break
        self.assertTrue(a.finished)
        self.assertEqual(a.result, "SIGNAL LOST")
        self.assertEqual(a.height, 0.0)

    def test_world_streams_for_hundreds_of_rows_without_growing_or_ending(self):
        a = RogueArena(seed=8)
        a.spawn_clock = math.inf
        a.next_boss_at = math.inf
        p = a.players[0]
        initial_speed, initial_interval = a.scroll_speed, a.spawn_interval
        for n in range(1, 460):
            a.camera_top = START_SCROLL - n
            p.y = -float(n)
            a.update(.01)
            self.assertFalse(a.finished)
            self.assertGreaterEqual(a.max_y - a.min_y, a.rows)
            self.assertLess(a.max_y - a.min_y, 28)
            self.assertTrue(all(a.in_bounds(c) for c in a.walls|a.crates))
        self.assertGreater(a.threat, 10)
        self.assertGreater(a.height, 400)
        self.assertGreater(a.scroll_speed, initial_speed)
        self.assertLess(a.spawn_interval, initial_interval)

    def test_wave_enters_above_and_boss_summons_faster_crawlers(self):
        a = RogueArena(seed=4)
        sounds = []
        a.sound = lambda name, pan: sounds.append(name)
        self.assertTrue(a.spawn_from_top("crawler"))
        crawler = a.enemies[0]
        self.assertLess(crawler.y, a.camera_top)
        self.assertEqual(crawler.pos, (int(crawler.x), int(crawler.y)))
        p = a.players[0]
        a.height = FIRST_BOSS
        a.camera_top = -FIRST_BOSS - 7
        a.min_y = min(a.min_y, -FIRST_BOSS-7)
        a.extend_map()
        p.y = -float(FIRST_BOSS)
        a.spawn_wave(0)
        boss = next(e for e in a.enemies if e.kind == "broodkeeper")
        self.assertLess(boss.y, a.camera_top)
        self.assertGreater(boss.hp, 4)
        boss.x, boss.y = p.x, p.y - 2
        boss.cooldown = 0
        # The ring signals a summon before the first runners appear.
        a.update_enemies(.01)
        self.assertGreater(boss.summoning, 0)
        self.assertFalse(any(e.summoned for e in a.enemies))
        a.update_enemies(1.0)
        runners = [e for e in a.enemies if e.summoned]
        self.assertEqual(len(runners), 2)
        self.assertTrue(all(e.kind == "crawler" and e.speed_boost > crawler.speed_boost
                            and distance(p.pos, e.pos) >= 2 for e in runners))
        self.assertEqual(sounds[:4], ["enemy_spawn", "boss_spawn", "charge", "summon"])

    def test_explosion_hits_warden_once_per_bomb_not_every_frame_and_loot_sounds(self):
        a = self.open_room()
        p = a.players[0]
        p.x, p.y = (5, -2)
        enemy = Enemy("warden", 8, -2, 4, 4, 2)
        a.enemies = [enemy]
        cues = []
        a.sound = lambda name, pan: cues.append(name)
        a.explode(enemy.pos, 1, owner=p.number)
        for _ in range(8):
            a.update(.02)
        self.assertEqual(enemy.hp, 3)
        for _ in range(3):
            a.explode(enemy.pos, 1, owner=p.number)
        self.assertEqual(a.kills, 1)
        self.assertEqual(len(a.items), 2)
        p.x, p.y = next(iter(a.items))
        a.collect_item(p)
        self.assertIn("enemy_down", cues)
        self.assertIn("pickup", cues)

    def test_firepower_adds_one_tile_and_never_exceeds_five(self):
        for a in (self.open_room(), Arena(humans=4)):
            p = a.players[0]
            p.x = a.cols // 2
            p.y = 0 if a.is_rogue else a.rows // 2
            if not a.is_rogue:
                a.walls = {(x,y) for x,y in a.walls if x in (0,a.cols-1) or y in (0,a.rows-1)}
            a.crates.clear()
            for n in range(8):
                for code in "FSB":
                    a.items[p.pos] = code
                    a.collect_item(p)
                reach = min(MAX_LEVEL, 2 + n)
                self.assertEqual((p.power,p.capacity,p.speed+1), (reach,reach,reach))
                self.assertEqual(len(a.rays(p.pos, p.power)), 1 + 4*reach)
            self.assertEqual(len(a.explode(p.pos, 99)), 1 + 4*MAX_LEVEL)

    def test_coop_keeps_running_when_only_one_pilot_falls_behind(self):
        a = self.open_room()
        p, q = a.players[0], a.players[3]
        p.x, p.y = (13, 0)
        q.x, q.y = (14, 0)
        a.explode(p.pos, 1, owner=p.number)
        a.explode(p.pos, 1, owner=p.number)
        self.assertEqual((p.hp, q.hp), (2, 3))
        p.y = a.bottom
        a.update(.01)
        self.assertFalse(p.alive)
        self.assertTrue(q.alive)
        self.assertFalse(a.finished)


class DepthRunEntryTests(unittest.TestCase):
    def test_analog_stick_keeps_both_axes_and_partial_speed(self):
        g = Game()
        self.addCleanup(pg.quit)
        controller = Mock()
        controller.get_axis.side_effect = lambda axis: {
            pg.CONTROLLER_AXIS_LEFTX: 16384, pg.CONTROLLER_AXIS_LEFTY: -12288,
        }[axis]
        controller.get_button.return_value = False
        g.pads.slots[2] = {"id": 31, "pad": controller, "joy": Mock()}
        g.claims = [None, None, 2, None]
        g.mode = "rogue"
        g.start()
        x, y = g.directions()[2]
        self.assertAlmostEqual(x / y, -.5 / .375)
        self.assertLess(math.hypot(x, y), .7)
        p = g.arena.players[2]
        start_x, start_y = p.x, p.y
        g.update(.08)
        self.assertGreater(p.x, start_x)
        self.assertLess(p.y, start_y)
        self.assertTrue(p.moving)

    def test_keyboard_diagonals_in_fullscreen_and_pause_stops_the_world(self):
        g = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

        def press(key):
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
            g.events()
            g.update(1 / 60)
            g.draw()

        for key in (pg.K_RETURN, pg.K_TAB, pg.K_F11, pg.K_RETURN):
            press(key)
        self.assertTrue(g.fullscreen)
        self.assertEqual((WIDTH, HEIGHT), (1280, 720))
        self.assertTrue(g.arena.is_rogue)
        self.assertEqual(g.claims, ["keyboard", None, None, None])
        p = g.arena.players[0]
        x, y = p.x, p.y
        with patch.object(pg.key, "get_pressed", return_value=defaultdict(bool, {pg.K_w: True, pg.K_d: True})):
            for _ in range(20):
                g.update(1/60)
        self.assertAlmostEqual(p.x-x, y-p.y)
        press(pg.K_SPACE)
        self.assertEqual(len(g.arena.bombs), 1)
        press(pg.K_p)
        top = g.arena.camera_top
        self.assertEqual(g.state, "pause")
        self.assertEqual(g.audio_scene, "rogue_pause")
        press(pg.K_F2)
        self.assertEqual(g.state, "audio")
        self.assertEqual(g.audio_scene, "rogue_pause")
        self.assertEqual(g.arena.camera_top, top)
        press(pg.K_ESCAPE)
        self.assertEqual(g.state, "pause")

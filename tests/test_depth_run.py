import os
from collections import defaultdict, deque
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import DIRS, Game, HEIGHT, MAX_LEVEL, RogueArena, STARTER_POWER, WIDTH, Arena
from rogue_run import Enemy, SLIDE_TIME, SPECS, distance


class DepthRunTests(unittest.TestCase):
    def open_room(self):
        a = RogueArena(seats=(0, 3), seed=13)
        a.crates.clear()
        a.walls = {(x, y) for x, y in a.walls
                   if x in (0, a.cols - 1) or y in (0, a.rows - 1)}
        return a

    def test_seeded_decks_are_wide_and_have_reachable_enemies_and_hatch(self):
        seen = set()
        for seed in range(12):
            a = RogueArena(seats=(0, 3), seed=seed)
            b = RogueArena(seats=(0, 3), seed=seed)
            self.assertEqual(a.walls, b.walls)
            self.assertEqual(a.crates, b.crates)
            self.assertGreater(a.cols / a.rows, 1.77)
            for depth in range(1, MAX_LEVEL + 1):
                self.assertEqual(a.depth, depth)
                self.assertTrue(all(distance(p.pos, (a.cols//2, a.rows//2)) <= 2
                                    for p in a.players if p.alive))
                floor = a.flood_floor(a.players[0].pos)
                self.assertIn(a.hatch, floor)
                self.assertTrue(all(e.pos in floor for e in a.enemies))
                self.assertEqual(len(set(e.pos for e in a.enemies)), len(a.enemies))
                seen.add(frozenset(a.crates))
                a.descend()
        self.assertGreater(len(seen), 52)

    def test_single_player_stays_alive_and_only_joined_seats_are_active(self):
        a = RogueArena(seats=(2,), seed=4)
        self.assertEqual([p.alive for p in a.players], [False, False, True, False])
        self.assertEqual(a.players[2].pos, (a.cols//2, a.rows//2))
        a.update(0.1)
        self.assertFalse(a.finished)
        self.assertTrue(any(e.kind == "crawler" for e in a.enemies))
        self.assertTrue(any(e.kind == "skimmer" for e in a.enemies))

    def test_floor_transition_keeps_upgrades_and_caps_at_deck_five(self):
        a = RogueArena(seed=16)
        p = a.players[0]
        p.power = 4
        p.hp = 1
        p.x, p.y = a.hatch
        a.update(.01)
        self.assertEqual(a.depth, 1)
        for floor in range(1, MAX_LEVEL + 1):
            if floor >= 3:
                self.assertTrue(any(e.kind == "warden" and e.hp == 4 for e in a.enemies))
            a.enemies.clear()
            p.x, p.y = a.hatch
            a.update(.01)
            self.assertEqual(a.finished, floor == MAX_LEVEL)
            self.assertEqual(p.power, 4)
            if not a.finished:
                self.assertEqual(a.depth, floor + 1)
                self.assertEqual(p.hp, min(3, 1 + floor))
                self.assertGreater(a.transition, 0)
                self.assertFalse(a.use_ability(p))
                px, py = p.x, p.y
                a.update(SLIDE_TIME, {0: (1, 0)})
                self.assertEqual((p.x, p.y), (px, py))
                self.assertIsNone(a.departing)
        self.assertEqual(a.result, "DEPTH RUN CLEARED")
        self.assertEqual(a.depth, MAX_LEVEL)

    def test_firepower_adds_one_tile_per_upgrade_and_all_perks_cap(self):
        for a in (self.open_room(), Arena(humans=4)):
            p = a.players[0]
            p.x, p.y = (a.cols // 2, a.rows // 2)
            a.walls = {(x, y) for x, y in a.walls
                       if x in (0, a.cols - 1) or y in (0, a.rows - 1)}
            a.crates.clear()
            for n in range(8):
                for code in "FSB":
                    a.items[p.pos] = code
                    a.collect_item(p)
                reach = min(MAX_LEVEL, STARTER_POWER + n + 1)
                self.assertEqual(p.power, reach)
                self.assertEqual(p.capacity, reach)
                self.assertEqual(p.speed + 1, reach)
                self.assertEqual(len(a.rays(p.pos, p.power)), 1 + 4 * reach)
            self.assertTrue(a.place(p))
            self.assertEqual(a.bombs[0].power, MAX_LEVEL)
            self.assertEqual(len(a.explode(p.pos, 999)), 1 + 4 * MAX_LEVEL)

    def test_warden_takes_multiple_distinct_hits_and_drops_upgrade(self):
        a = self.open_room()
        p = a.players[0]
        p.x, p.y = (4, 2)
        enemy = Enemy("warden", 8, 7, 4, 4, 2)
        a.enemies = [enemy]
        a.explode(enemy.pos, 1, owner=p.number)
        for _ in range(8):
            a.update(.02)
        self.assertEqual(enemy.hp, 3)
        for _ in range(3):
            a.explode(enemy.pos, 1, owner=p.number)
        self.assertEqual(a.kills, 1)
        self.assertEqual(len(a.items), 2)
        self.assertTrue(set(a.items.values()) & set("FB"))
        a.update(0)
        self.assertTrue(a.hatch_open)
        self.assertFalse(a.enemies)

    def test_skimmer_charge_is_dodgeable_and_warden_attack_hits_harder(self):
        a = self.open_room()
        p = a.players[0]
        p.x, p.y = (13, 7)
        skimmer = Enemy("skimmer", 10, 7, 1, 1, 0)
        a.enemies = [skimmer]
        a.update(.01)
        self.assertIn(p.pos, skimmer.warning)
        p.x, p.y = (13, 6)
        for _ in range(60):
            a.update(1 / 60)
        self.assertEqual(p.hp, 3)
        warden = Enemy("warden", 10, 6, 4, 4, 0)
        a.enemies = [warden]
        a.update(.01)
        self.assertIn(p.pos, warden.warning)
        for _ in range(66):
            a.update(1 / 60)
        self.assertEqual(p.hp, 1)
        self.assertGreater(SPECS["warden"][2], SPECS["crawler"][2])

    def test_team_damage_off_own_bombs_hurt_at_most_once_and_wipe_ends_run(self):
        a = self.open_room()
        p, q = (a.players[i] for i in (0, 3))
        p.x, p.y = (13, 7)
        q.x, q.y = (14, 7)
        a.explode(p.pos, 1, owner=p.number)
        for _ in range(10):
            a.update(.05)
        self.assertEqual(p.hp, 2)
        self.assertEqual(q.hp, 3)
        for player in (p, q):
            player.hp = 1
            player.invulnerable = 0
            a.damage_player(player, 1)
        a.update(.01)
        self.assertTrue(a.finished)
        self.assertEqual(a.result, "SIGNAL LOST")

    def test_an_enemy_steps_on_the_ice_trap_and_slows_down(self):
        a = self.open_room()
        p = a.players[0]
        p.x, p.y = (5, 5)
        p.ability, p.charges = "slow bomb", 2
        enemy = Enemy("crawler", 5, 5, 1, 1, 3)
        a.enemies = [enemy]
        self.assertTrue(a.use_ability(p))
        p.x, p.y = (6, 5)
        for _ in range(3):
            a.update(.01)
        self.assertGreater(enemy.chill, 0)
        self.assertGreater(p.hp, 0)
        self.assertFalse(a.bombs)

    def test_rockets_and_lasers_damage_rogue_enemies(self):
        for kind in ("laser", "rocket"):
            a = self.open_room()
            p = a.players[0]
            p.x, p.y, p.facing = (5, 5, (1, 0))
            p.ability, p.charges = kind, 2
            target = Enemy("warden", 8, 5, 4, 4, 3)
            a.enemies = [target]
            a.use_ability(p)
            a.update_rockets(.35)
            self.assertEqual(target.hp, 3)


class DepthRunEntryTests(unittest.TestCase):
    def test_setup_enters_roguelike_solo_and_matches_fullscreen_aspect(self):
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
        press(pg.K_SPACE)
        self.assertEqual(len(g.arena.bombs), 1)
        press(pg.K_p)
        self.assertEqual(g.state, "pause")
        press(pg.K_F2)
        self.assertEqual(g.state, "audio")
        press(pg.K_ESCAPE)
        self.assertEqual(g.state, "pause")


if __name__ == "__main__":
    unittest.main()

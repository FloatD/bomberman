import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Game, RogueArena
from rogue_run import Enemy, FIRST_GATE


class BombSafetyTests(unittest.TestCase):
    def test_easy_and_normal_bomb_immunity_protects_the_whole_team_but_still_breaks_a_gate_and_hits_enemies(self):
        for difficulty, owner_hp in (("hard", 2), ("normal", 3), ("easy", 3)):
            with self.subTest(difficulty=difficulty):
                a = RogueArena(seats=(0, 1, 2), seed=12, difficulty=difficulty)
                owner, teammate = a.players[:2]
                x, y = a.cols // 2, -FIRST_GATE + 1
                owner.x, owner.y = x, y
                teammate.x, teammate.y = x - 1, y
                a.enemies = [Enemy("crawler", x, y + 1, 1, 1, 3)]
                self.assertIn((x, y-1), a.crates)
                self.assertTrue(a.place(owner))
                a.bombs[0].fuse = 0
                a.update(.01)

                self.assertEqual(owner.hp, owner_hp)
                self.assertEqual(teammate.hp, 3)
                # Enter an already-burning tile as the player who planted the bomb.
                owner.x, owner.y = x, y + 2
                owner.invulnerable = 0
                a.move(owner, (0, -1), .2)
                self.assertEqual(owner.pos, (x, y + 1))
                self.assertEqual(owner.hp, owner_hp - (difficulty == "hard"))
                self.assertNotIn((x, y-1), a.crates)
                self.assertFalse(a.enemies)
                self.assertEqual(a.kills, 1)
                self.assertTrue(a.items)

    def test_rockets_enemy_attacks_and_the_edge_are_unchanged_on_easy(self):
        a = RogueArena(seats=(0, 1), seed=2, difficulty="easy")
        owner, teammate = a.players[:2]
        x, y = owner.pos
        # The same fire-protection hook must not catch unplanted rocket explosions.
        a.explode((x, y), 1, owner=owner.number, planted=False)
        self.assertEqual(owner.hp, 2)
        self.assertEqual(teammate.hp, 3)
        owner.invulnerable = 0
        owner.x, owner.y = (x, y + 2)
        a.enemies = [Enemy("crawler", owner.x, owner.y, 1, 1, 10)]
        a.update_enemies(.01)
        self.assertEqual(owner.hp, 1)
        owner.y = a.bottom
        a.update(.01)
        self.assertFalse(owner.alive)
        self.assertTrue(teammate.alive)


class DifficultyMenuTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

    def key(self, key):
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
        self.game.events()
        self.game.draw()

    def test_change_difficulty_in_match_setup_and_keep_it_for_retries(self):
        g = self.game
        self.key(pg.K_RETURN)
        self.assertNotIn("rogue_difficulty", [r[0] for r in g.setup_rows()])
        self.key(pg.K_TAB)
        g.rogue_classes = False
        self.assertEqual(g.rogue_difficulty, "normal")
        self.key(pg.K_DOWN)
        self.assertEqual(g.setup_rows()[g.setup_focus][1], "Difficulty")
        self.key(pg.K_LEFT)
        self.assertEqual(g.rogue_difficulty, "easy")
        self.key(pg.K_RETURN)
        self.assertEqual(g.arena.difficulty, "easy")
        p = g.arena.players[0]
        self.key(pg.K_SPACE)
        g.arena.bombs[0].fuse = 0
        g.update(.01)
        self.assertEqual(p.hp, 3)

        previous = g.arena
        previous.finished = True
        self.key(pg.K_RETURN)
        self.assertIsNot(g.arena, previous)
        self.assertEqual(g.arena.difficulty, "easy")

    def test_starting_depth_run_without_changing_difficulty_is_normal(self):
        self.game.rogue_classes = False
        for k in (pg.K_RETURN, pg.K_TAB, pg.K_RETURN, pg.K_SPACE):
            self.key(k)
        a = self.game.arena
        self.assertEqual(a.difficulty, "normal")
        a.bombs[0].fuse = 0
        self.game.update(.01)
        self.assertEqual(a.players[0].hp, 3)

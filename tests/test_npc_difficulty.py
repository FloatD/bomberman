import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Arena, Bomb, Game, HARD_REACTION_TIME


class NpcDifficultyTests(unittest.TestCase):
    def scenario(self, level):
        arena = Arena(seed=1, npc_difficulty=level)
        arena.crates.clear()
        human, bot, *others = arena.players
        human.x, human.y = 5, 3
        bot.x, bot.y = 3, 3
        for player in others:
            player.alive = False
        return arena, human, bot

    def test_easy_targets_crates_but_not_players_and_ignores_specials(self):
        a, human, bot = self.scenario("easy")
        human.x = 4
        self.assertIsNone(a.bot_direction(bot))
        self.assertFalse(a.bombs)
        a.items[bot.pos] = "L"
        a.collect_item(bot)
        self.assertEqual(bot.ability, "bomb")
        self.assertEqual(a.items[bot.pos], "L")

        a.crates.add((3, 4))
        for _ in range(20):
            a.bot_direction(bot)
            if a.bombs:
                break
        self.assertTrue(a.bombs)
        self.assertIsNotNone(a.bot_direction(bot))

    def test_medium_takes_clear_shot(self):
        a, human, bot = self.scenario("medium")
        bot.ability, bot.charges = "laser", 2
        a.bot_direction(bot)
        self.assertFalse(human.alive)

    def test_hard_reacts_to_opportunity_only_after_delay(self):
        a, opponent, bot = self.scenario("hard")
        opponent.human = False
        bot.ability, bot.charges = "laser", 2
        a.bot_direction(bot)
        self.assertTrue(opponent.alive)
        a.time -= HARD_REACTION_TIME - .01
        a.bot_direction(bot)
        self.assertTrue(opponent.alive)
        a.time -= .02
        a.bot_direction(bot)
        self.assertFalse(opponent.alive)

    def test_hard_restarts_delay_when_it_loses_shot(self):
        a, human, bot = self.scenario("hard")
        bot.ability, bot.charges = "laser", 2
        a.bot_direction(bot)
        a.time -= .1
        human.y = 4
        a.bot_direction(bot)
        human.y = 3
        a.time -= .2
        a.bot_direction(bot)
        self.assertTrue(human.alive)
        a.time -= HARD_REACTION_TIME + .01
        a.bot_direction(bot)
        self.assertFalse(human.alive)

    def test_hard_positions_and_detects_hazards_with_delay(self):
        a, human, bot = self.scenario("hard")
        self.assertEqual(a.bot_direction(bot), (1, 0))
        a.bombs.append(Bomb((4, 3), human.number, 1))
        self.assertIsNone(a.bot_direction(bot))
        a.time -= HARD_REACTION_TIME + .01
        self.assertIsNotNone(a.bot_direction(bot))

    def test_setup_applies_difficulty_to_new_match_with_other_rules(self):
        game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()
        for key in (pg.K_SPACE, pg.K_RETURN, pg.K_DOWN, pg.K_SPACE, pg.K_DOWN,
                    pg.K_DOWN, pg.K_RIGHT, pg.K_RETURN):
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
            game.events()
            game.draw()
        self.assertEqual(game.state, "play")
        self.assertEqual(game.arena.enabled_specials, "T")
        self.assertEqual(game.arena.npc_difficulty, "hard")

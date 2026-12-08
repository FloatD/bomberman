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

    def test_easy_bombs_crates_with_an_escape_but_does_not_hunt_players(self):
        a, human, bot = self.scenario("easy")
        human.x = 4
        self.assertIsNone(a.bot_direction(bot))
        self.assertFalse(a.bombs)

        a.crates.add((3, 4))
        for _ in range(20):
            a.bot_direction(bot)
            if a.bombs:
                break
        self.assertTrue(a.bombs)
        self.assertIsNotNone(a.bot_direction(bot))

    def test_easy_routes_to_and_collects_special_pickups(self):
        for item, ability in (("L", "laser"), ("R", "rocket"), ("T", "slow bomb")):
            with self.subTest(item=item):
                a, _, bot = self.scenario("easy")
                a.items[(4, 3)] = item
                for _ in range(36):
                    a.update(1 / 60)
                self.assertEqual(bot.ability, ability)
                self.assertEqual(bot.charges, 2)
                self.assertNotIn((4, 3), a.items)

    def test_easy_laser_fires_at_a_distant_crate_and_can_hit_bystanders(self):
        a, human, bot = self.scenario("easy")
        bot.ability, bot.charges = "laser", 2
        a.update(1 / 60)
        self.assertTrue(human.alive)
        self.assertEqual(bot.charges, 2)

        a.crates.add((8, 3))
        bot.think = 0
        a.update(1 / 60)
        self.assertNotIn((8, 3), a.crates)
        self.assertFalse(human.alive)
        self.assertTrue(bot.alive)
        self.assertEqual(bot.charges, 1)

    def test_easy_does_not_laser_a_bomb_between_it_and_a_crate(self):
        a, human, bot = self.scenario("easy")
        bot.ability, bot.charges = "laser", 2
        # The bomb is beyond its own blast range from the bot.
        a.crates.add((8, 3))
        bomb = Bomb((6, 3), human.number, 2)
        a.bombs.append(bomb)
        a.update(1 / 60)
        self.assertGreater(bomb.fuse, 0)
        self.assertEqual(bot.charges, 2)
        self.assertIn((8, 3), a.crates)

    def test_easy_rocket_backs_away_from_a_point_blank_crate(self):
        a, human, bot = self.scenario("easy")
        human.x, human.y = 11, 5
        bot.ability, bot.charges = "rocket", 2
        a.crates.add((4, 3))
        self.assertEqual(a.bot_direction(bot), (-1, 0))
        self.assertFalse(a.rockets)
        self.assertEqual(bot.charges, 2)
        for _ in range(120):
            a.update(1 / 60)
        self.assertNotIn((4, 3), a.crates)
        self.assertTrue(bot.alive)

    def test_easy_rocket_can_hit_a_bystander_but_not_at_point_blank_range(self):
        a, human, bot = self.scenario("easy")
        bot.ability, bot.charges = "rocket", 2
        a.crates.add((8, 3))
        human.x = 4
        a.bot_direction(bot)
        self.assertFalse(a.rockets)
        self.assertEqual(bot.charges, 2)
        human.x = 6
        for _ in range(40):
            a.update(1 / 60)
        self.assertFalse(human.alive)
        self.assertTrue(bot.alive)
        self.assertEqual(bot.charges, 1)
        self.assertIn((8, 3), a.crates)

    def test_easy_rocket_accounts_for_a_player_moving_toward_the_muzzle(self):
        a, human, bot = self.scenario("easy")
        bot.ability, bot.charges = "rocket", 2
        a.crates.add((8, 3))
        human.x, human.move_target = 4.8, (4, 3)
        self.assertEqual(human.pos, (5, 3))
        self.assertFalse(a.easy_rocket_safe(bot, bot.pos, (1, 0)))
        self.assertIsNone(a.easy_crate_shot(bot, bot.pos))

    def test_easy_rocket_ignores_players_without_a_crate_target(self):
        a, human, bot = self.scenario("easy")
        bot.ability, bot.charges = "rocket", 2
        human.x = 8
        self.assertIsNone(a.bot_direction(bot))
        self.assertFalse(a.rockets)
        self.assertTrue(human.alive)

    def slow_traps_in_corner(self, level):
        a, human, bot = self.scenario(level)
        human.x, human.y = 15, 13
        bot.x, bot.y = 2, 1
        a.crates.update({(4, 1), (3, 2), (2, 3), (1, 4)})
        a.bombs.extend(
            Bomb(cell, human.number, 1, slow=True, noticed_by=frozenset({bot.number}))
            for cell in ((3, 1), (1, 3))
        )
        return a, bot

    def test_easy_crosses_a_known_slow_trap_and_bombs_the_crates(self):
        a, bot = self.slow_traps_in_corner("easy")
        self.assertEqual(a.bot_direction(bot), (1, 0))

        for _ in range(60):
            a.update(1 / 60)
            if bot.slow_timer:
                break
        self.assertEqual(bot.pos, (3, 1))
        self.assertTrue(bot.alive)
        self.assertGreater(bot.slow_timer, 0)
        self.assertFalse(any(b.pos == (3, 1) for b in a.bombs))

        saw_regular_bomb = False
        for _ in range(600):
            a.update(1 / 60)
            saw_regular_bomb |= any(b.owner == bot.number and not b.slow for b in a.bombs)
            if (4, 1) not in a.crates:
                break
        self.assertTrue(saw_regular_bomb)
        self.assertNotIn((4, 1), a.crates)
        self.assertTrue(bot.alive)

    def test_easy_crosses_consecutive_traps_before_bombing_a_crate(self):
        a, bot = self.slow_traps_in_corner("easy")
        bot.x = 1
        a.walls.add((1, 2))  # Both traps are on the only approach.
        a.bombs[1].pos = (2, 1)
        for _ in range(660):
            a.update(1 / 60)
            if (4, 1) not in a.crates:
                break
        self.assertNotIn((4, 1), a.crates)
        self.assertFalse(any(b.slow for b in a.bombs))
        self.assertTrue(bot.alive)

    def test_medium_still_avoids_noticed_slow_traps(self):
        a, bot = self.slow_traps_in_corner("medium")
        for _ in range(180):
            a.update(1 / 60)
        self.assertFalse(bot.slow_timer)
        self.assertEqual({b.pos for b in a.bombs}, {(3, 1), (1, 3)})
        self.assertIn((4, 1), a.crates)

    def test_easy_does_not_cross_a_trap_tile_with_lethal_fire(self):
        a, bot = self.slow_traps_in_corner("easy")
        a.fire[(3, 1)] = 2
        self.assertEqual(a.bot_direction(bot), (-1, 0))
        for _ in range(60):
            a.update(1 / 60)
            self.assertNotEqual(bot.pos, (3, 1))
        self.assertTrue(bot.alive)

    def test_easy_checks_that_its_bomb_escape_does_not_require_a_slow_trap(self):
        a, human, bot = self.scenario("easy")
        a.walls.update({(3, 2), (3, 4), (2, 2), (2, 4), (1, 2), (1, 4)})
        a.crates.add((4, 3))
        trap = Bomb((2, 3), human.number, 1, slow=True)
        a.bombs.append(trap)
        self.assertFalse(a.bot_can_bomb(bot, bot.pos))
        a.bombs.remove(trap)
        self.assertTrue(a.bot_can_bomb(bot, bot.pos))

    def test_easy_prefers_a_trap_free_escape_from_its_own_bomb(self):
        a, human, bot = self.scenario("easy")
        a.bombs.append(Bomb(bot.pos, bot.number, 1))
        trap = Bomb((3, 2), human.number, 1, slow=True)
        a.bombs.append(trap)
        self.assertEqual(a.bot_direction(bot), (0, 1))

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

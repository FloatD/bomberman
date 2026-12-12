import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Game, RogueArena
from rogue_run import Enemy, ROGUE_CLASSES, SHIELD_RECHARGE


class DifficultyClassTests(unittest.TestCase):
    def safe_arena(self, **options):
        a = RogueArena(seed=8, **options)
        a.crates.clear()
        a.walls = {c for c in a.walls if c[0] in (0, a.cols - 1)}
        a.spawn_clock = 100
        return a

    def test_scrolling_has_three_distinct_speeds_and_hard_matches_original(self):
        easy, normal, hard = [self.safe_arena(difficulty=d) for d in ("easy", "normal", "hard")]
        self.assertLess(easy.scroll_speed, normal.scroll_speed)
        self.assertLess(normal.scroll_speed, hard.scroll_speed)
        self.assertEqual(hard.scroll_speed, .56)
        for a in (easy, normal, hard):
            a.update(1)
        self.assertGreater(easy.camera_top, normal.camera_top)
        self.assertGreater(normal.camera_top, hard.camera_top)
        self.assertAlmostEqual(hard.camera_top, -7.56)

    def test_random_rolls_independently_per_seat_and_covers_all_five_classes(self):
        rolls = [tuple(p.rogue_class for p in RogueArena(
            seats=(0, 1, 2, 3), classes_enabled=True, seed=i).players) for i in range(60)]
        self.assertEqual(set().union(*map(set, rolls)), set(ROGUE_CLASSES))
        self.assertTrue(any(len(set(row)) < len(row) for row in rolls))
        self.assertTrue(any(len(set(row)) == len(row) for row in rolls))
        solo = self.safe_arena(seats=(2,), classes_enabled=True)
        self.assertIn(solo.players[2].rogue_class, ROGUE_CLASSES)
        self.assertTrue(all(p.rogue_class == "classic" for p in solo.players if not p.alive))
        selected = self.safe_arena(seats=(0, 2, 3), class_choices={0: "melee", 2: "classic", 3: "random"})
        self.assertEqual([p.rogue_class for p in selected.players[:3]], ["melee", "classic", "classic"])
        self.assertIn(selected.players[3].rogue_class, ROGUE_CLASSES)
        classic = self.safe_arena(seats=(0, 1, 2, 3))
        self.assertEqual({p.rogue_class for p in classic.players}, {"classic"})

    def test_knight_has_five_hearts_and_one_hit_shield_with_difficulty_recharge(self):
        for difficulty in ("easy", "normal", "hard"):
            with self.subTest(difficulty=difficulty):
                a = self.safe_arena(seats=(0, 1, 2, 3), difficulty=difficulty, class_choices={0: "knight"})
                p = next(p for p in a.players if p.rogue_class == "knight")
                self.assertEqual((p.hp, p.max_hp), (5, 5))
                a.damage_player(p, 2)
                self.assertEqual(p.hp, 5)
                self.assertEqual(p.shield_wait, SHIELD_RECHARGE[difficulty])
                a.update(1.05)
                self.assertGreater(p.shield_wait, 0)
                a.damage_player(p, 1)
                self.assertEqual(p.hp, 4)
                for _ in range(200):
                    if p.shield_wait <= 0:
                        break
                    a.update(.05, {q.number: (0, -0.5) for q in a.players if q.alive})
                self.assertTrue(p.alive)
                self.assertEqual(p.shield_wait, 0)
                a.damage_player(p, 1)
                self.assertEqual(p.hp, 4)

    def test_cap_applies_to_blast_arms_and_independent_pickup_stacks(self):
        a = self.safe_arena(upgrade_cap=8)
        p = a.players[0]
        for _ in range(12):
            for item in "BFSLRT":
                a.items[p.pos] = item
                a.collect_item(p)
        self.assertEqual((p.capacity, p.power, p.speed+1), (8, 8, 8))
        self.assertEqual(p.specials, {"L": 8, "R": 8, "T": 8})
        a.place(p)
        self.assertEqual(a.bombs[0].power, 8)
        fire = a.explode(p.pos, 99, owner=p.number)
        self.assertIn((p.pos[0]+8, p.pos[1]), fire)
        self.assertNotIn((p.pos[0]+9, p.pos[1]), fire)

    def test_specials_do_not_overwrite_each_other_or_replace_class_bomb(self):
        a = self.safe_arena()
        p = a.players[0]
        for item in "LRLT":
            a.items[p.pos] = item
            a.collect_item(p)
        self.assertEqual(p.specials, {"L": 4, "R": 2, "T": 2})
        self.assertTrue(a.use_special(p, "L"))
        self.assertEqual(p.specials, {"L": 3, "R": 2, "T": 2})
        self.assertTrue(a.beams)
        self.assertFalse(a.use_special(p, "R"))  # shared firing cooldown
        self.assertTrue(a.use_ability(p))
        self.assertFalse(a.bombs[0].slow)
        p.x += 1
        self.assertTrue(a.use_special(p, "T"))
        self.assertTrue(a.bombs[-1].slow)
        self.assertEqual(p.specials["T"], 1)
        self.assertEqual(p.ability, "bomb")

    def test_sentry_shoots_at_one_per_second_without_hurting_pilots(self):
        # Tick the sentry separately to hold the target still while measuring cadence.
        from rogue_sentry import update_sentries
        a = self.safe_arena(seats=(0, 1))
        p, q = a.players[:2]
        p.x, p.y = 14., 0.
        q.x, q.y = 15., 0.
        enemy = Enemy("warden", 17., 0., 4, 4, 10)
        a.enemies = [enemy]
        cues = []
        a.sound = lambda name, pan: cues.append(name)
        a.items[p.pos] = "U"
        a.collect_item(p)
        self.assertTrue(a.use_special(p, "U"))
        self.assertNotIn("U", p.specials)
        blocker = (16, 0)
        a.crates.add(blocker)
        for _ in range(20):
            update_sentries(a, .05)
        self.assertNotIn("sentry", cues)
        a.crates.remove(blocker)
        for _ in range(19):
            update_sentries(a, .05)
        self.assertEqual(cues.count("sentry"), 1)
        self.assertEqual(enemy.hp, 3)
        for _ in range(20):
            update_sentries(a, .05)
        self.assertEqual(cues.count("sentry"), 2)
        self.assertEqual(enemy.hp, 2)
        self.assertEqual((p.hp, q.hp), (3, 3))

    def test_weapons_off_excludes_sentry_and_ranged_pickups_but_not_ice(self):
        a = self.safe_arena(weapons=False)
        p = a.players[0]
        for item in "LRUT":
            a.items[p.pos] = item
            a.collect_item(p)
        self.assertEqual(p.specials, {"T": 2})


class ClassSetupTests(unittest.TestCase):
    def test_setup_switches_classes_and_cap_without_changing_versus(self):
        g = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

        def press(key):
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
            g.events()
            g.update(1/60)
            g.draw()

        press(pg.K_RETURN)
        self.assertNotIn("rogue_classes", [row[0] for row in g.setup_rows()])
        press(pg.K_TAB)
        rows = [row[0] for row in g.setup_rows()]
        for field in ("rogue_classes", "rogue_upgrade_cap"):
            g.setup_focus = rows.index(field)
            press(pg.K_RIGHT)
        press(pg.K_RETURN)
        self.assertFalse(g.arena.classes_enabled)
        self.assertEqual(g.arena.upgrade_cap, 6)
        self.assertEqual(g.arena.players[0].rogue_class, "classic")
        g.arena.add_special(g.arena.players[0], "U", 1)
        press(pg.K_f)
        self.assertEqual(len(g.arena.sentries), 1)

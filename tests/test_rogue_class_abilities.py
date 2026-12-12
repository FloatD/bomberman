import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from blast_arena import Arena, Bomb, Game, RogueArena
from rogue_class_abilities import (
    CLASS_WAIT, KNIGHT_SUPER_RADIUS, NECRO_RADIUS, SEEK_STEP, SUPER_HOLD, SUPER_WAIT,
    THROW_RANGE, THROW_STEP, advance_class_bombs,
)
from rogue_run import ROGUE_CLASSES, SHIELD_RECHARGE, SUPER_ITEM


def open_arena(skill, difficulty="easy"):
    a = RogueArena(seats=(0, 1), seed=42, class_choices={0: skill}, difficulty=difficulty)
    a.crates.clear()
    a.walls = {cell for cell in a.walls if cell[0] in (0, a.cols - 1)}
    a.spawn_clock = 100
    a.players[0].x, a.players[0].y, a.players[0].facing = 8., 0., (1, 0)
    a.players[1].x, a.players[1].y = 23., 0.
    return a, a.players[0]


class ClassBombTests(unittest.TestCase):
    def test_ranger_throws_to_range_and_caps_bonus_blast_for_balance(self):
        a, p = open_arena("ranged")
        p.power = 5
        self.assertTrue(a.class_action(p))
        bomb = a.bombs[0]
        self.assertEqual((bomb.rogue_motion, bomb.rogue_direction, bomb.power), ("throw", (1, 0), 2))
        for step in range(1, THROW_RANGE + 1):
            advance_class_bombs(a, THROW_STEP)
            self.assertEqual(bomb.pos, (8 + step, 0))
        a.update(.01)
        self.assertFalse(a.bombs)
        self.assertEqual(a.blast_visuals[0][0], (8 + THROW_RANGE, 0))
        self.assertIn((10 + THROW_RANGE, 0), a.fire)
        self.assertNotIn((11 + THROW_RANGE, 0), a.fire)

    def test_ranger_hits_a_crate_without_throwing_through_it(self):
        a, p = open_arena("ranged")
        a.crates.add((11, 0))
        a.class_action(p)
        bomb = a.bombs[0]
        advance_class_bombs(a, THROW_STEP * THROW_RANGE)
        self.assertEqual((bomb.pos, bomb.fuse), ((10, 0), 0))
        a.update(.01)
        self.assertNotIn((11, 0), a.crates)
        self.assertNotIn((12, 0), a.fire)

    def test_ranger_at_point_blank_leaves_a_short_timed_bomb_with_escape(self):
        a, p = open_arena("ranged")
        a.walls.add((9, 0))
        a.class_action(p)
        bomb = a.bombs[0]
        self.assertIsNone(bomb.rogue_motion)
        self.assertGreater(bomb.fuse, .5)
        self.assertEqual(bomb.pos, (8, 0))

    def test_necromancer_routes_around_obstructions_to_nearest_enemy(self):
        a, p = open_arena("necromancer")
        a.walls.add((9, 0))
        a.crates.add((10, 0))
        near = a.spawn_enemy("crawler", (11, 0))
        far = a.spawn_enemy("crawler", (1, 1))
        a.class_action(p)
        bomb = a.bombs[0]
        self.assertEqual(bomb.rogue_motion, "seek")
        for _ in range(5):
            advance_class_bombs(a, SEEK_STEP)
            self.assertNotIn(bomb.pos, a.walls | a.crates)
        self.assertEqual((bomb.pos, bomb.fuse), (near.pos, 0))
        a.update(.01)
        self.assertEqual((near.hp, far.hp), (0, 1))
        self.assertEqual(a.ring_blasts[0][2], NECRO_RADIUS)

    def test_necromancer_cannot_take_firepower_but_can_plant_to_open_crates(self):
        a, p = open_arena("necromancer")
        a.items[p.pos] = "F"
        a.collect_item(p)
        self.assertEqual((p.power, a.items[p.pos]), (1, "F"))
        q = a.players[1]
        q.x, q.y = p.pos
        a.collect_item(q)
        self.assertEqual(q.power, 2)
        a.crates.add((9, 0))
        a.use_ability(p)
        bomb = a.bombs[0]
        self.assertIsNone(bomb.rogue_motion)
        self.assertEqual(bomb.rogue_radius, NECRO_RADIUS)
        bomb.fuse = 0.
        a.update(.02)
        self.assertNotIn((9, 0), a.crates)
        self.assertNotIn((10, 0), a.fire)

    def test_melee_bomb_lobs_one_tile_and_has_a_real_cooldown(self):
        a, p = open_arena("melee")
        self.assertTrue(a.start_class_action(p))
        bomb = a.bombs[0]
        self.assertEqual((bomb.pos, bomb.rogue_motion), ((8, 0), "uppercut"))
        self.assertFalse(a.start_class_action(p))
        a.update(.2)
        self.assertEqual((bomb.pos, bomb.rogue_motion), ((9, 0), None))
        self.assertTrue(0 < bomb.fuse < .55)
        a.update(.6)
        self.assertFalse(a.bombs)
        self.assertFalse(a.start_class_action(p))
        a.update(CLASS_WAIT["melee"])
        self.assertTrue(a.start_class_action(p))

    def test_a_is_always_a_timed_bomb_and_ice_traps_dont_move(self):
        for skill in ROGUE_CLASSES:
            with self.subTest(skill=skill):
                a, p = open_arena(skill)
                self.assertTrue(a.use_ability(p))
                bomb = a.bombs[0]
                self.assertIsNone(bomb.rogue_motion)
                self.assertEqual(bomb.pos, p.pos)
                p.x += 1
                a.add_special(p, "T", 1)
                self.assertTrue(a.use_special(p, "T"))
                trap = a.bombs[-1]
                self.assertTrue(trap.slow)
                self.assertIsNone(trap.rogue_motion)

    def test_no_chain_even_if_second_bomb_was_due_in_the_same_frame(self):
        a, p = open_arena("ranged")
        a.bombs[:] = [Bomb((8, 0), 0, 1, 0), Bomb((9, 0), 1, 4, 0)]
        a.crates.add((12, 0))
        log = []
        a.sound = lambda name, pan: log.append(name)
        a.update(.016)
        self.assertEqual(log.count("blast"), 1)
        self.assertEqual(log.count("fizzle"), 1)
        self.assertIn((12, 0), a.crates)
        self.assertFalse(a.bombs)
        self.assertNotIn((10, 0), a.fire)

    def test_fire_fizzles_a_new_bomb_and_even_an_existing_ice_trap(self):
        a, p = open_arena("classic")
        a.bombs.append(Bomb((9, 0), 1, 1, slow=True))
        a.explode(p.pos, 1)
        self.assertFalse(a.bombs)
        a.use_ability(p)
        self.assertTrue(a.bombs)
        a.update(.016)
        self.assertFalse(a.bombs)
        self.assertFalse(a.slow_blast)

    def test_versus_still_chains(self):
        a = Arena(seed=8)
        a.walls, a.crates = set(), set()
        a.bombs[:] = [Bomb((8, 7), 0, 1, 0), Bomb((9, 7), 0, 4, 2)]
        a.resolve_bombs()
        self.assertEqual(len(a.blast_visuals), 2)
        self.assertIn((13, 7), a.fire)


class PushAndSuperTests(unittest.TestCase):
    def test_stack_of_exactly_three_mixed_objects_shifts_without_overlap(self):
        a, p = open_arena("pusher")
        a.walls.add((9, 0))
        a.crates.add((10, 0))
        a.bombs.append(Bomb((11, 0), 1, 1))
        self.assertTrue(a.class_action(p))
        self.assertIn((10, 0), a.walls)
        self.assertIn((11, 0), a.crates)
        self.assertEqual(a.bombs[0].pos, (12, 0))
        self.assertEqual(a.bombs[0].slide_direction, (1, 0))

    def test_cannot_push_four_or_slide_objects_into_players_rails_or_loot(self):
        a, p = open_arena("pusher")
        a.crates.update({(9, 0), (10, 0), (11, 0), (12, 0)})
        self.assertFalse(a.class_action(p))
        self.assertEqual(len(a.crates), 4)
        a.crates.remove((12, 0))
        a.players[1].x = 12.51  # body touches the destination from the next tile
        self.assertFalse(a.class_action(p))
        a.players[1].x = 23
        a.items[(12, 0)] = "B"
        self.assertFalse(a.class_action(p))
        p.x = a.cols - 2
        self.assertFalse(a.class_action(p))
        self.assertIn((a.cols - 1, 0), a.walls)

    def test_pusher_can_also_walk_into_a_box_to_shove_it(self):
        a, p = open_arena("pusher")
        a.crates.add((9, 0))
        a.move(p, (1, 0), .25)
        self.assertEqual(a.crates, {(10, 0)})
        self.assertGreater(p.x, 8.25)

    def test_only_broodmother_loot_unlocks_one_super_per_pilot(self):
        a, p = open_arena("knight")
        self.assertFalse(a.class_action(p, boosted=True))
        for kind in ("crawler", "skimmer", "warden"):
            a.loot(a.spawn_enemy(kind, (12, 0)))
        self.assertNotIn(SUPER_ITEM, a.items.values())
        a.loot(a.spawn_enemy("broodkeeper", (12, -1)))
        self.assertEqual(list(a.items.values()).count(SUPER_ITEM), 1)
        core = next(c for c, item in a.items.items() if item == SUPER_ITEM)
        classic = a.players[1]
        classic.x, classic.y = p.x, p.y = core
        a.collect_item(classic)
        self.assertFalse(classic.super_ready)
        a.collect_item(p)
        self.assertTrue(p.super_ready)
        self.assertNotIn(SUPER_ITEM, a.items.values())

    def test_knight_nova_is_3_point_5_radius_consumes_shield_and_obeys_walls(self):
        a, p = open_arena("knight", difficulty="hard")
        p.super_ready = True
        a.walls.add((9, 0))
        self.assertTrue(a.start_class_action(p))
        a.update(SUPER_HOLD)
        inside = a.spawn_enemy("warden", (6, -2))
        behind_wall = a.spawn_enemy("warden", (10, 0))
        outside = a.spawn_enemy("warden", (5, -2))
        self.assertTrue(a.stop_class_action(p))
        self.assertEqual(a.ring_blasts[0][2], KNIGHT_SUPER_RADIUS)
        self.assertEqual((inside.hp, behind_wall.hp, outside.hp), (1, 4, 4))
        self.assertEqual(p.hp, 5)
        self.assertEqual(p.shield_wait, SHIELD_RECHARGE["hard"])
        self.assertEqual(p.super_wait, SUPER_WAIT["knight"])

    def test_all_other_supers_upgrade_the_expected_dimension(self):
        for skill, damage, radius in (("necromancer", 3, NECRO_RADIUS),
                                      ("ranged", 2, 2.45), ("melee", 2, 2.20)):
            with self.subTest(skill=skill):
                a, p = open_arena(skill)
                a.spawn_enemy("warden", (12, 0))
                p.super_ready = True
                self.assertTrue(a.start_class_action(p))
                a.update(SUPER_HOLD)
                self.assertTrue(a.stop_class_action(p))
                b = a.bombs[0]
                self.assertEqual((b.rogue_super, b.rogue_damage, b.rogue_radius), (True, damage, radius))
                self.assertEqual(p.super_wait, SUPER_WAIT[skill])
                self.assertFalse(a.class_action(p, boosted=True))
        a, p = open_arena("pusher")
        p.super_ready = True
        a.crates.update({(9, 0), (10, 0), (11, 0)})
        self.assertTrue(a.class_action(p, boosted=True))
        self.assertEqual(a.crates, {(12, 0), (13, 0), (14, 0)})
        self.assertEqual(p.super_wait, SUPER_WAIT["pusher"])


class ClassInputTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

    def press(self, key):
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
        self.game.events()

    def test_class_picker_can_choose_a_class_and_keyboard_controls_are_distinct(self):
        g = self.game
        self.press(pg.K_RETURN); self.press(pg.K_TAB)
        g.rogue_classes = "pick"
        self.press(pg.K_RETURN)
        self.assertEqual(g.state, "class_select")
        g.draw()
        self.press(pg.K_LEFT)  # Previous from Random is Melee.
        self.press(pg.K_RETURN)
        a, p = g.arena, g.arena.players[0]
        self.assertEqual(p.rogue_class, "melee")
        self.press(pg.K_SPACE)
        self.assertIsNone(a.bombs[0].rogue_motion)
        p.x += 1
        self.press(pg.K_c)
        self.assertEqual(a.bombs[1].rogue_motion, "uppercut")
        g.draw()

    def test_controller_left_face_press_and_release_charge_and_fire_nova(self):
        g = self.game
        g.mode, g.rogue_classes = "rogue", "pick"
        g.claims = [0, None, None, None]
        g.pads.slots[0] = {"id": 41, "pad": object(), "joy": None}
        g.pads.motion = lambda slot: (0, 0)
        g.class_choices[0] = "knight"
        g.start()
        p = g.arena.players[0]
        p.super_ready = True
        pg.event.post(pg.event.Event(pg.CONTROLLERBUTTONDOWN, instance_id=41,
                                    button=pg.CONTROLLER_BUTTON_X))
        g.events()
        self.assertEqual(p.action_hold, 0.)
        g.update(SUPER_HOLD)
        g.draw()
        pg.event.post(pg.event.Event(pg.CONTROLLERBUTTONUP, instance_id=41,
                                    button=pg.CONTROLLER_BUTTON_X))
        g.events()
        self.assertIsNone(p.action_hold)
        self.assertEqual(g.arena.ring_blasts[-1][2], 3.5)

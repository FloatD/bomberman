# Blast Arena

A widescreen Bomberman-style game for up to four local players. Play Versus or climb together in Depth Run.

```sh
python -m pip install -r requirements.txt
python blast_arena.py
```

- **Lobby:** Press **A** on each controller or **Space** on the keyboard to claim a seat. Versus fills unclaimed seats with NPCs; Depth Run only uses joined players. Press the Xbox **Menu** (☰) button or **Enter** to continue.
- **Match setup:** Use the D-pad, left stick or arrow keys to navigate, and **A**, **Space** or left/right to change a setting. Set **Game mode** to **Versus** or **Depth Run** (or press **Tab** to switch). In Versus, choose Normal, Random Maze, Portal Works or Maze + Portals, and toggle laser/rocket drops and slow-bomb drops independently. Regular bombs and bomb/speed upgrades stay enabled. Press **Menu** or **Enter** to start, or **B** or **Esc** to return to the lobby.
- **In game:** Move with the left stick, D-pad, WASD or arrow keys. Press **A** or **Space** to use your current ability. Press **Menu** or **P** to pause.
- **Display (16:9):** Click **Fullscreen** in the lobby, Match Setup or pause menu. Press **F11** or the Xbox **View** button to toggle it at any time without restarting the round. Switching back restores your previous window size.
- **Audio:** Click **Audio settings** in the lobby, Match Setup or pause menu, or press **F2** / Xbox **Y** there. Switch the soundtrack on or off and change music and sound effects independently. Preferences are saved on this computer. The current track quiets down while paused without restarting.

In Versus Match Setup, press **F1** or controller **X** to show the debug crate-weight editor. Use up/down to select a row and left/right (or the on-screen minus/plus buttons) to change its weight. The percentages are shares of item drops, not chances per crate. These overrides apply to rounds started with debug mode on, and **Reset weights** restores the JSON defaults. Nothing is written to the file.

Run the automated tests with `python -m unittest discover -s tests`.

Slow bombs use a snowflake icon on the board, in drops, and in the HUD. Planted traps fade after five seconds but stay armed until triggered.

## Depth Run (endless roguelike)

In Match Setup, choose **Game mode → Depth Run** (or press **Tab**). Join with controllers for local co-op, or start straight away for solo keyboard play. Move freely in any direction with WASD, arrows, the D-pad or the analog stick. Bombs still plant on the grid, and lasers and rockets aim in four directions.

The arena continuously scrolls down as you climb **up**. Random left, center and right lanes are linked by open landings. Blast through a crate gate and keep climbing before the trailing edge catches you. You start with three hearts, and the rising pressure never resets to a new room or level. The scroll speeds up, enemies arrive more frequently, and tougher variants appear the higher you go. Beat your own height on the next run.

- **Crawler** chases you straight through planted bombs.
- **Skimmer** flies over crates and marks a straight lane before firing.
- **Warden** takes at least four hits and telegraphs a two-heart shockwave.
- **Broodmother** first arrives at 32 m, then hovers near the top of the screen and summons fast Crawlers that must navigate around walls and crates. An amber ring telegraphs each summon.

**Difficulty:** Easy scrolls slowest and Normal is faster. Planted bombs don't damage players on either. Hard keeps the original scroll speed and lets your own planted bombs hurt you. Enemy attacks and the trailing edge are dangerous on all difficulties. A Depth Run blast cancels any other bomb it catches with a fizzle, not a second explosion. Versus still has chain reactions.

**Classes:** Choose **Random**, **Off**, or **Pick class** in Match Setup. Random rolls each pilot independently every run, including on retries. Two players can roll the same class. Pick class lets each pilot choose a class, Random or Off on the next screen. **A / Space** plants a timed bomb; **X / C** uses the class weapon. Classes Off lets X fire a stocked laser or rocket instead.

| Class | X / C | Super Core enhancement (hold, then release X / C) |
| --- | --- | --- |
| Knight | Spend your one-hit shield on a close burst and knock enemies back. Five hearts; the shield recharges after 4/6/9 seconds on Easy/Normal/Hard. | Nova: a 3.5-tile-radius circular explosion that deals 3 damage. Requires a ready shield. |
| Ranged | Throw a bomb up to six tiles, then detonate on impact or at the end of its throw. A point-blank throw lands with a short fuse. | Mortar: up to eight tiles with a wider circular blast. |
| Necromancer | Send a ghost bomb to follow nearby enemies around walls. Both the planted and homing bombs have a small circular blast. Longer Blast pickups are left for other pilots. | Wraith: hunts faster and farther and does triple damage, without increasing the blast radius. |
| Pusher | Walk into or shove a line of up to three crates, interior walls, or regular bombs. The front bomb can slide until it hits something. | Ram: push that same line up to three tiles if there's room. |
| Melee | Toss a bomb up and into the next tile; it lands with a short fuse. | Ground Slam: a short toss with a heavier circular blast. |

Only the **Broodmother** drops a Super Core. Pick up the purple and gold gem to unlock that class's super for the rest of the run. Hold the class button for about 0.6 seconds and release to use it; tapping still uses the normal class weapon. Supers have longer cooldowns. Each pilot can claim one core, and later Broodmothers let other pilots unlock theirs.

**Upgrades:** Set the cap from **2 to 10** (default **5**) in Match Setup. Firepower adds exactly one tile per direction per pickup for standard bombs. Walls still stop blasts and crates stop an arm on impact. Laser, rocket, ice, and Sentry pickups stack separately. **Q / B** fires laser, **R / Y** fires rocket, **E / RB** deploys ice, and **F / LB** deploys a Sentry. A deployed Sentry lasts 12 seconds and takes one shot per second at visible enemies.

Depth Run has its own soundtrack, *Redline Below*, and distinct pickup, fuse, explosion, enemy and boss effects. Versus keeps *Undertow Circuit*. The shared **F2 / Xbox Y** audio settings still let you mute music or adjust it separately from effects.

## Portal Works

Each starting corner has a portal two tiles away. Stop on a pad for about half a second, or hold **E** on the keyboard or **RB** (right bumper) on a controller for a quicker jump to the pad with the matching color and dot count. Just walking across a pad does nothing. Step off and back on to jump automatically again, or release and hold the button to return. Other players don't block an exit, but a regular bomb or active fire does. Only players travel; blasts, projectiles and kicked bombs do not. Bots can use a pad when it offers a safe shortcut toward crates.

**Maze + Portals** puts two linked pairs in a newly generated Random Maze. Each corner has a path to a pad three to five steps away, with no crates blocking that route. **Random Maze** still has no portals.

## Push upgrade

Pick up the mint-green bomb-and-arrow badge to unlock **Push** for the rest of the round. Walk into a regular planted bomb with the movement controls to kick it in that direction. There has to be room to start the slide. It explodes when it hits a wall, crate, player or another bomb, or when the original fuse runs out, whichever comes first. The blast can still hurt you. Ice traps can't be kicked and a kicked bomb doesn't travel through portals.

Push doesn't replace your current ability or stack. After you pick it up, crates you break won't roll Push again. If another Push is already on the ground, you leave it for a player who hasn't unlocked it.

## Crate drops

Edit [`crate_drops.json`](crate_drops.json) and restart the game to apply changes. Each destroyed crate rolls `drop_chance_percent` (0–100) once. When a crate drops an item, its chance of being a particular item is that item's weight divided by the sum of all eligible weights. Weights must be nonnegative whole numbers. Set a weight to 0 to remove that pickup.

The default is a 90% drop chance. With all drops eligible, Push has weight 6 out of 54, or 10% per crate. Items disabled in Match Setup don't count toward the total. Push is also excluded for anyone who already has it, or if no active human needs it. Older configuration files without a `push` weight still load; add the weight to enable that drop. If no eligible items have a positive weight, crates drop nothing.

## NPC difficulty

Set NPC difficulty in Match Setup before starting. **Easy** collects special pickups, uses lasers and rockets to clear crates, and avoids dangerous shots. Easy bots don't target players, but can hit anyone in the way. They cross slow-bomb traps to reach crates and still take the slowdown. **Medium** uses pickups and attacks when it has a shot. **Hard** seeks attack angles against any opponent, but has a 240 ms reaction delay for new threats or attack opportunities (plus the next decision tick). It doesn't wait to escape a bomb it placed itself.

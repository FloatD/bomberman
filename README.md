# Blast Arena

A widescreen Bomberman-style game for up to four local players. Play Versus or descend together in Depth Run.

```sh
python -m pip install -r requirements.txt
python blast_arena.py
```

- **Lobby:** Press **A** on each controller or **Space** on the keyboard to claim a seat. Versus fills unclaimed seats with NPCs; Depth Run only uses joined players. Press the Xbox **Menu** (☰) button or **Enter** to continue.
- **Match setup:** Use the D-pad, left stick or arrow keys to navigate, and **A**, **Space** or left/right to change a setting. Set **Game mode** to **Versus** or **Depth Run** (or press **Tab** to switch). In Versus, choose Normal, Random Maze, Portal Works or Maze + Portals, and toggle laser/rocket drops and slow-bomb drops independently. Regular bombs and bomb/speed upgrades stay enabled. Press **Menu** or **Enter** to start, or **B** or **Esc** to return to the lobby.
- **In game:** Move with the left stick, D-pad, WASD or arrow keys. Press **A** or **Space** to use your current ability. Press **Menu** or **P** to pause.
- **Display (16:9):** Click **Fullscreen** in the lobby, Match Setup or pause menu. Press **F11** or the Xbox **View** button to toggle it at any time without restarting the round. Switching back restores your previous window size.
- **Audio:** Click **Audio settings** in the lobby, Match Setup or pause menu, or press **F2** / Xbox **Y** there. Switch the soundtrack on or off and change music and sound effects independently. Preferences are saved on this computer. The original loop, *Undertow Circuit*, plays continuously and quiets down while paused.

In Versus Match Setup, press **F1** or controller **X** to show the debug crate-weight editor. Use up/down to select a row and left/right (or the on-screen minus/plus buttons) to change its weight. The percentages are shares of item drops, not chances per crate. These overrides apply to rounds started with debug mode on, and **Reset weights** restores the JSON defaults. Nothing is written to the file.

Run the automated tests with `python -m unittest discover -s tests`.

Slow bombs use a snowflake icon on the board, in drops, and in the HUD. Planted traps fade after five seconds but stay armed until triggered.

## Depth Run (roguelike)

In Match Setup, choose **Game mode → Depth Run**. Join with up to four local players, or just start to play solo on the keyboard. You spawn near the center with three hearts. Clear all enemies, then head to the lit hatch at the bottom to scroll down to the next randomized deck. Get through **five decks** to clear the run. Upgrades carry forward, and surviving players recover one heart per deck. A wiped team starts over. Your own bombs still hurt you, but your teammates' don't.

- **Crawler** chases you straight through planted bombs. Cut a corner and lure it into your blast.
- **Skimmer** marks a straight lane before it fires. Step sideways when you see the warning.
- **Warden** has **four health** and a telegraphed shockwave that deals two hearts. It first appears on deck three.

Enemies drop upgrade badges. Blast range, bomb capacity and speed levels cap at **5**. Each firepower pickup adds **one tile per direction**, never multiplies blast range; walls still stop blasts and crates stop an arm on impact. The cap applies to Versus too. Separate bombs can still chain. Skimmers and Wardens can also drop special weapons if enabled.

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

# Blast Arena

A local multiplayer Bomberman-style game for up to four players.

```sh
python -m pip install -r requirements.txt
python blast_arena.py
```

- **Lobby:** Press **A** on each controller or **Space** on the keyboard to claim a seat. Unclaimed seats are NPCs. Press the Xbox **Menu** (☰) button or **Enter** to continue.
- **Match setup:** Use the D-pad, left stick or arrow keys to navigate, and **A**, **Space** or left/right to change a setting. Choose Normal or Random Maze, and toggle laser/rocket drops and slow-bomb drops independently. Regular bombs and bomb/speed upgrades stay enabled. Press **Menu** or **Enter** to start, or **B** or **Esc** to return to the lobby.
- **In game:** Move with the left stick, D-pad, WASD or arrow keys. Press **A** or **Space** to use your current ability. Press **Menu** or **P** to pause.

Run the automated tests with `python -m unittest discover -s tests`.

## NPC difficulty

Set NPC difficulty in Match Setup before starting. **Easy** clears crates and avoids hazards but doesn't hunt players or collect special weapons. **Medium** uses pickups and attacks when it has a shot. **Hard** seeks attack angles against any opponent, but has a 240 ms reaction delay for new threats or attack opportunities (plus the next decision tick). It doesn't wait to escape a bomb it placed itself.

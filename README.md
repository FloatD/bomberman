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

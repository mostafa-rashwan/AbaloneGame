"""Play the current AI against the first version of the AI from git history.

    python tools/ai_match.py hard --games 8

Each random opening is played twice with colours swapped. Both sides get the
same thinking time, a fifth of the normal limit so that a match ends quickly.
"""

import argparse
import random
import subprocess
import sys
import time
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from game.ai import MinimaxAI  # noqa: E402
from game.game_engine import BLACK, WHITE, GameEngine  # noqa: E402

ORIGINAL = "dbb9e6e:game/game_engine.py"
MODES = {"easy": "standard", "medium": "king", "hard": "hard"}
SPEED_UP = 5
OPENING_PLIES = 4
MAX_PLIES = 160


def load_original_engine():
    source = subprocess.run(
        ["git", "show", ORIGINAL], cwd=ROOT, capture_output=True, text=True,
        encoding="utf-8", check=True,
    ).stdout
    module = types.ModuleType("original_engine")
    exec(source, module.__dict__)
    # Both sides must play by the corrected push rule.
    module.GameEngine._can_inline_move = GameEngine._can_inline_move
    return module.GameEngine


def play(job):
    difficulty, seed, new_side = job
    original = load_original_engine()
    clock = time.perf_counter
    time.time = lambda: clock() * SPEED_UP

    random.seed(seed)
    engine = GameEngine(MODES[difficulty])
    for _ in range(OPENING_PLIES):
        engine.apply_group_move(*random.choice(sorted(engine.get_valid_moves())))

    plies = 0
    while not engine.is_game_over() and plies < MAX_PLIES:
        if engine.current_player == new_side:
            move = MinimaxAI(engine).get_ai_move(difficulty)
        else:
            move = original.load_state(engine.serialize_state()).get_ai_move(difficulty)
        engine.apply_group_move(*move)
        plies += 1

    captured = (engine.black_out, engine.white_out)
    if new_side == BLACK:
        captured = captured[::-1]
    winner = engine.get_winner()
    result = "unfinished" if winner is None else "win" if winner == new_side else "loss"
    return result, captured, plies


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("difficulty", choices=MODES)
    parser.add_argument("--games", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    jobs = [(args.difficulty, i // 2, (WHITE, BLACK)[i % 2]) for i in range(args.games)]
    totals = {"win": 0, "loss": 0, "unfinished": 0}
    marbles = [0, 0]
    with ProcessPoolExecutor(args.workers) as pool:
        for result, captured, plies in pool.map(play, jobs):
            totals[result] += 1
            marbles = [a + b for a, b in zip(marbles, captured)]
            print(f"{result:<10} captured {captured[0]}, lost {captured[1]}, {plies} plies", flush=True)
    print(f"{args.difficulty}: {totals}, marbles captured {marbles[0]}, lost {marbles[1]}")


if __name__ == "__main__":
    main()

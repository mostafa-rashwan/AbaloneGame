"""One game from start to finish, as plain data that can be stored as JSON.

Used by the Django views and by the version that runs inside the browser,
so nothing here may depend on Django.
"""

from .ai import MinimaxAI
from .game_engine import BLACK, WHITE, GameEngine
from .modes import MODES

SIDES = {WHITE: "player", BLACK: "ai"}


class NotYourTurn(Exception):
    pass


class BadMove(Exception):
    pass


def new_game(level):
    engine = GameEngine(MODES[level]["setup"])
    return {"level": level, "engine": engine.serialize_state(), "history": []}


def play_human(game, data):
    """Play the move sent by the page: {"group": [[q, r], ...], "direction": [dq, dr]}."""
    engine = _engine_for_turn(game, WHITE)
    try:
        move = tuple(sorted(tuple(cell) for cell in data["group"])), tuple(data["direction"])
    except (KeyError, TypeError):
        raise BadMove("The move could not be read.")
    if move not in engine.get_valid_moves():
        raise BadMove("That move is not allowed.")
    _play(game, engine, move)


def play_ai(game):
    engine = _engine_for_turn(game, BLACK)
    _play(game, engine, MinimaxAI(engine).get_ai_move(game["level"]))


def _engine_for_turn(game, player):
    engine = GameEngine.load_state(game["engine"])
    if engine.is_game_over() or engine.current_player != player:
        raise NotYourTurn
    return engine


def _play(game, engine, move):
    group, direction = move
    side = SIDES[engine.current_player]
    captured_before = engine.white_out + engine.black_out
    engine.apply_group_move(group, direction)
    game["history"].append({
        "side": side,
        "group": group,
        "direction": direction,
        "captured": engine.white_out + engine.black_out > captured_before,
    })
    game["engine"] = engine.serialize_state()


def describe(game):
    """Everything the page needs to draw the position."""
    engine = GameEngine.load_state(game["engine"])
    game_over = engine.is_game_over()
    turn = SIDES[engine.current_player]
    return {
        "board": game["engine"]["board"],
        "captured": {"player": engine.black_out, "ai": engine.white_out},
        "kingCaptured": engine.white_king_out or engine.black_king_out,
        "turn": turn,
        "gameOver": game_over,
        "winner": SIDES.get(engine.get_winner()),
        "legalMoves": engine.get_valid_moves() if turn == "player" and not game_over else [],
        "history": game["history"],
    }

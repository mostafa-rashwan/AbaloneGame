import json

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .ai import MinimaxAI
from .game_engine import BLACK, WHITE, GameEngine
from .modes import MODES

SIDES = {WHITE: "player", BLACK: "ai"}


def _load_game(request):
    """Return (game, engine) from the session, or (None, None)."""
    game = request.session.get("game")
    if not game:
        return None, None
    return game, GameEngine.load_state(game["engine"])


def _play(request, game, engine, move):
    """Apply a legal move, add it to the history and save the game."""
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
    request.session["game"] = game


def _state(game, engine):
    """Everything the page needs to draw the position."""
    game_over = engine.is_game_over()
    turn = SIDES[engine.current_player]
    return {
        "board": engine.serialize_state()["board"],
        "captured": {"player": engine.black_out, "ai": engine.white_out},
        "kingCaptured": engine.white_king_out or engine.black_king_out,
        "turn": turn,
        "gameOver": game_over,
        "winner": SIDES.get(engine.get_winner()),
        "legalMoves": engine.get_valid_moves() if turn == "player" and not game_over else [],
        "history": game["history"],
    }


@never_cache
def game(request):
    saved, engine = _load_game(request)
    if saved is None:
        return redirect("home:home")
    return render(request, "game/game.html", {
        "level": saved["level"],
        "mode": MODES[saved["level"]],
        "state": _state(saved, engine),
    })


@require_POST
def start_game(request):
    level = request.POST.get("level")
    if level not in MODES:
        return redirect("home:home")
    engine = GameEngine(MODES[level]["setup"])
    request.session["game"] = {
        "level": level,
        "engine": engine.serialize_state(),
        "history": [],
    }
    return redirect("game:game")


@require_POST
def make_move(request):
    game, engine = _load_game(request)
    if game is None:
        return JsonResponse({"error": "There is no game in progress."}, status=409)
    if engine.is_game_over() or engine.current_player != WHITE:
        return JsonResponse({"error": "It is not your turn."}, status=409)

    try:
        data = json.loads(request.body)
        move = tuple(sorted(tuple(cell) for cell in data["group"])), tuple(data["direction"])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "The move could not be read."}, status=400)
    if move not in engine.get_valid_moves():
        return JsonResponse({"error": "That move is not allowed."}, status=400)

    _play(request, game, engine, move)
    return JsonResponse(_state(game, engine))


@require_POST
def ai_move(request):
    game, engine = _load_game(request)
    if game is None:
        return JsonResponse({"error": "There is no game in progress."}, status=409)
    if engine.is_game_over() or engine.current_player != BLACK:
        return JsonResponse({"error": "It is not the AI's turn."}, status=409)

    _play(request, game, engine, MinimaxAI(engine).get_ai_move(game["level"]))
    return JsonResponse(_state(game, engine))

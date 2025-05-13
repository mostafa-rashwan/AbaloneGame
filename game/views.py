import json

from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .modes import MODES
from .play import BadMove, NotYourTurn, describe, new_game, play_ai, play_human


@never_cache
def game(request):
    game = request.session.get("game")
    if not game:
        return redirect("home:home")
    return render(request, "game/game.html", {
        "level": game["level"],
        "mode": MODES[game["level"]],
        "state": describe(game),
    })


@require_POST
def start_game(request):
    level = request.POST.get("level")
    if level not in MODES:
        return redirect("home:home")
    request.session["game"] = new_game(level)
    return redirect("game:game")


@require_POST
def make_move(request):
    try:
        data = json.loads(request.body)
    except ValueError:
        return JsonResponse({"error": "The move could not be read."}, status=400)
    return _take_turn(request, lambda game: play_human(game, data))


@require_POST
def ai_move(request):
    return _take_turn(request, play_ai)


def _take_turn(request, play):
    game = request.session.get("game")
    if not game:
        return JsonResponse({"error": "There is no game in progress."}, status=409)
    try:
        play(game)
    except NotYourTurn:
        return JsonResponse({"error": "It is not this side's turn."}, status=409)
    except BadMove as error:
        return JsonResponse({"error": str(error)}, status=400)
    request.session["game"] = game
    return JsonResponse(describe(game))

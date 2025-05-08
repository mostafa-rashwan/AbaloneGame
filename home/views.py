from django.shortcuts import render

from game.game_engine import GameEngine
from game.modes import MODES


def home(request):
    boards = {
        level: GameEngine(mode["setup"]).serialize_state()["board"]
        for level, mode in MODES.items()
    }
    return render(request, "home/home.html", {"modes": MODES, "boards": boards})

from django.shortcuts import render

from game.game_engine import GameEngine
from game.modes import MODES


def home_context():
    boards = {
        level: GameEngine(mode["setup"]).serialize_state()["board"]
        for level, mode in MODES.items()
    }
    return {"modes": MODES, "boards": boards}


def home(request):
    return render(request, "home/home.html", home_context())

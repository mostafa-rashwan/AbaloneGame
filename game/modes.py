"""The three ways to play. The key is also the AI level, see game/ai.py."""

MODES = {
    "easy": {
        "name": "Easy",
        "setup": "standard",
        "pieces": "14 marbles each",
        "goal": "Push 6 black marbles off the board.",
        "opponent": "Looks 2 turns ahead and overlooks most of its options.",
    },
    "medium": {
        "name": "King",
        "setup": "king",
        "pieces": "6 marbles and a king each",
        "goal": "Push the black king off the board. Other captures do not count.",
        "opponent": "Looks 3 turns ahead and protects its king.",
    },
    "hard": {
        "name": "Expert",
        "setup": "hard",
        "pieces": "13 marbles and a king each",
        "goal": "Push off 6 black marbles, or the black king.",
        "opponent": "Looks up to 4 turns ahead, for at most a second and a half.",
    },
}

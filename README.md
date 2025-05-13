# Abalone

A browser version of the board game Abalone, played against a computer opponent.
The rules and the AI are written in Python; the page is plain JavaScript and SVG. It runs
either with Django or, as in the online version, entirely inside the browser. It started as coursework for an AI 1 course.

**Play it here: https://mostafa-rashwan.github.io/AbaloneGame/**

![Expert game with two white marbles selected and an arrow for the push they can make](docs/game.jpg)

## Run it

Needs Python 3.12 or newer (Django 6.0 does not support older versions).

```powershell
git clone https://github.com/mostafa-rashwan/AbaloneGame.git
cd AbaloneGame
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

On macOS or Linux, activate with `source venv/bin/activate`. Then open
http://127.0.0.1:8000/. `migrate` creates a small SQLite file that stores the
games in progress.

Run the tests with `python manage.py test`.

## How to play

You play White and move first.

- Move one, two or three of your marbles in a straight line, one step in any of the six directions.
- Click the marbles to select them, then click an arrow. Only legal moves get an arrow, and dashed rings show where the marbles will land.
- A line moving along its own axis can push a shorter line of black marbles: two push one, three push one or two. The space behind them must be empty or off the board.
- Sideways moves cannot push.

The board also works from the keyboard: arrow keys move, Enter chooses, Escape clears the selection.

| Mode | Pieces per side | You win by pushing off |
| --- | --- | --- |
| Easy | 14 marbles | 6 marbles |
| King | 6 marbles and a king | the king |
| Expert | 13 marbles and a king | 6 marbles or the king |

Easy uses the standard rules and starting position, except that White moves first; in the
official rules Black does. King and Expert are variants made for this project.

![Home page with the three starting positions](docs/home.jpg)

## How the AI works

The AI is a minimax search with alpha-beta pruning, in [game/ai.py](game/ai.py).

- **Iterative deepening.** It searches one turn ahead, then two, and so on until it reaches the depth limit or runs out of time. An unfinished depth is thrown away and the last finished one decides.
- **Move ordering.** Moves that push a marble off are tried first, then other pushes, longer lines and moves towards the centre. Good moves first means more pruning. Below the first turn only the best-looking moves are searched, so the AI can miss a quiet reply.
- **Transposition table.** Positions reached by different move orders are scored once. Each score is stored as exact, a lower bound or an upper bound, because a pruned branch only gives a bound.

| Mode | Depth | Time limit | Moves searched per position | Evaluation |
| --- | --- | --- | --- | --- |
| Easy | 2 | 0.4 s | 8 | captured marbles plus random noise |
| King | 3 | 0.8 s | 14 | distance of both kings from the centre, attackers near the enemy king, captured marbles, a little noise |
| Expert | 4 | 1.5 s | 18 | captured marbles, control of the centre, lines ready to push, marbles that touch |

For its own first move Easy looks at 8 random moves, while King and Expert look at all of
them. Easy and King then pick at random among moves with nearly equal scores, so games differ.

### Compared with the first version

The first version of the AI scored positions backwards in two ways: losing a marble counted as
a gain, and the sign of the score depended on whether the search depth was odd or even.
`tools/ai_match.py` plays the current AI against that version, taken from the git history:

```powershell
python tools/ai_match.py hard --games 10 --workers 5
```

One run of 10 Expert games ended 9 to 1, with 48 marbles captured and 2 lost. Both sides had a
fifth of the normal thinking time. Results vary between runs because the search is limited by time.
In Easy and King mode most of these matches reach the 160-turn limit without a winner.

## The online version

GitHub Pages cannot run Django, so the online version loads the same Python files into the
browser with [Pyodide](https://pyodide.org), Python compiled to WebAssembly. They run in a web
worker, which keeps the page responsive while the AI thinks. The first visit downloads about
6 MB. Expert usually reaches depth 3 there instead of 4, because Python runs slower in a browser.

To update it after a change:

```powershell
python tools/build_site.py --publish
git push origin gh-pages
```

## Structure

```
game/game_engine.py   board, legal moves, pushes, end of game
game/ai.py            search and evaluation
game/modes.py         the three modes
game/play.py          one game from start to finish, shared by both versions
game/views.py         Django pages and the JSON calls for moves
game/tests.py         tests for the rules, the AI and the views
home/                 home page
static/board.js       board geometry and drawing, used by both pages
static/game.js        selecting marbles, sending moves, showing the state
static/server.js      connects the page to Django
static/in_browser.js  connects the page to Python in the browser
static/engine_worker.js  runs that Python
static/sound.js       sounds
tools/ai_match.py     match against the first version of the AI
tools/build_site.py   builds the online version
```

The Python code decides which moves are legal and sends the list with every position. The page
only looks moves up in it. A game survives a reload: Django keeps it in the session, the online
version in the browser's local storage.

## Limits

- One player against the computer; there is no two-player mode and no undo.
- The King mode AI defends well but rarely attacks, so careful play from both sides can go on for a long time. There is no draw rule for repeated positions.
- The Django settings are for running on your own machine: debug mode is on and the secret key is in the repository. Change both before putting it on a server.

## Author

Mostafa Mohamed Rashwan

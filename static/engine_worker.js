// Runs game/play.py with Pyodide (Python compiled to WebAssembly).

import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const FILES = ["__init__.py", "ai.py", "game_engine.py", "modes.py", "play.py"];

async function start() {
  const python = await loadPyodide();
  python.FS.mkdir("game");
  await Promise.all(FILES.map(async (name) => {
    const response = await fetch(`../game/${name}`);
    if (!response.ok) throw new Error(`${name} answered ${response.status}`);
    python.FS.writeFile(`game/${name}`, await response.text());
  }));
  return python.runPython(`
import json, sys
sys.path.insert(0, ".")
from game import play

def answer(message):
    message = json.loads(message)
    game = message["game"] or play.new_game(message["level"])
    if message["action"] == "ai":
        play.play_ai(game)
    else:
        play.play_human(game, message["move"])
    return json.dumps({"game": game, "state": play.describe(game)})

answer
`);
}

const ready = start();
ready.catch(() => {});  // reported when the page asks for a move

self.onmessage = async ({ data }) => {
  try {
    const answer = await ready;
    postMessage(JSON.parse(answer(JSON.stringify(data))));
  } catch (error) {
    postMessage({ error: String(error) });
  }
};

// Plays without a server: the Python files run inside the browser, in a worker
// so that the page stays responsive while the AI thinks. The game is kept in
// localStorage.

const LEVEL = document.body.dataset.level;
const STORAGE_KEY = `abalone-${LEVEL}`;

let worker = null;
let engineReady = false;
let saved = null;          // {game, state} after the first move

function startWorker() {
  worker ??= new Worker(document.body.dataset.worker, { type: "module" });
}

function ask(message) {
  return new Promise((resolve, reject) => {
    startWorker();
    const stop = (reason) => {
      worker?.terminate();
      worker = null;       // the next try starts a fresh one
      engineReady = false;
      reject(new Error(reason));
    };
    worker.onmessage = ({ data }) => {
      if (data.error) return stop(data.error);
      engineReady = true;
      resolve(data);
    };
    worker.onerror = (event) => stop(event.message);
    worker.postMessage(message);
  });
}

// Python takes a few seconds to load, so begin while the first move is chosen.
startWorker();

const backend = {
  errorMessage: "The game engine could not be loaded. Check your connection, then try again.",

  load() {
    const isNewGame = new URLSearchParams(location.search).has("new");
    if (isNewGame) {
      localStorage.removeItem(STORAGE_KEY);
      history.replaceState(null, "", location.pathname);
    }
    saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    // The page itself carries the starting position.
    return saved?.state ?? JSON.parse(document.getElementById("state").textContent);
  },

  async send(action, move) {
    if (!engineReady) renderStatus("Loading the Python engine. This takes a few seconds the first time.");
    saved = await ask({ action, move, level: LEVEL, game: saved?.game ?? null });
    localStorage.setItem(STORAGE_KEY, JSON.stringify(saved));
    return saved.state;
  },
};

// The game page: draws the state sent by the server and sends moves back.
// The server decides what is legal; this file only looks moves up in
// state.legalMoves.

const ARROWS = { "1,0": "→", "-1,0": "←", "0,1": "↗", "0,-1": "↙", "1,-1": "↘", "-1,1": "↖" };
const DIRECTIONS = Object.keys(ARROWS).map(parseCell);
const ANIMATION_MS = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 200;

const boardElement = document.getElementById("board");
const turnElement = document.getElementById("turn");
const messageElement = document.getElementById("message");
const retryButton = document.getElementById("retry");
const historyElement = document.getElementById("history");

let state = JSON.parse(document.getElementById("state").textContent);
let selection = [];        // selected cell keys
let busy = false;          // waiting for the server
let focused = "0,-2";      // the cell reached by Tab
const cells = {};          // cell key -> its <g> element

// ── Coordinates ───────────────────────────────────────────────

function step(key, direction, times = 1) {
  const [q, r] = parseCell(key);
  return `${q + direction[0] * times},${r + direction[1] * times}`;
}

// Official notation: letters for rows, numbers for diagonals, A1 at the lower left.
function cellName(key) {
  const [q, r] = parseCell(key);
  return "ABCDEFGHI"[r + 4] + (q + r + 5);
}

function touching(a, b) {
  return DIRECTIONS.some((direction) => step(a, direction) === b);
}

// ── Moves for the current selection ───────────────────────────

function sameCells(a, b) {
  return a.length === b.length && a.every((key) => b.includes(key));
}

function movesForSelection() {
  return state.legalMoves
    .filter(([group]) => sameCells(group.map(String), selection))
    .map(([group, direction]) => {
      const from = group.map(String);
      const landing = from.map((key) => step(key, direction));
      // A sideways move lands on several cells, and two moves can share one.
      // The cell that touches a single marble belongs to this move only.
      const target = landing.find(
        (key) => !from.includes(key) && from.filter((marble) => touching(marble, key)).length === 1
      );
      return { group, direction, landing, target };
    });
}

function isLine(keys) {
  return keys.length < 2 || DIRECTIONS.some((direction) =>
    keys.some((start) => sameCells(keys, keys.map((_, i) => step(start, direction, i)))));
}

// ── Drawing ───────────────────────────────────────────────────

function buildBoard() {
  drawPlate(boardElement);
  for (const key of Object.keys(state.board)) {
    const { x, y } = cellCentre(key);
    const cell = svg("g", { transform: `translate(${x} ${y})`, role: "button" }, boardElement);
    svg("circle", { class: "hole", r: HOLE_RADIUS }, cell);
    svg("g", { class: "contents" }, cell);
    svg("circle", { class: "focus", r: 49 }, cell);
    cell.addEventListener("click", () => chooseCell(key));
    cell.addEventListener("mouseenter", () => showLanding(key));
    cell.addEventListener("mouseleave", () => showLanding(null));
    cell.addEventListener("focus", () => showLanding(key));
    cells[key] = cell;
  }
}

function render() {
  const canAct = !busy && state.turn === "player" && !state.gameOver;
  const moves = canAct ? movesForSelection() : [];
  const last = state.history.at(-1);
  const lastLanding = last ? last.group.map((cell) => step(String(cell), last.direction)) : [];
  boardElement.classList.toggle("can-act", canAct);

  for (const [key, cell] of Object.entries(cells)) {
    const piece = state.board[key];
    const own = PIECE_SIDE[piece] === "player";
    const selected = selection.includes(key);
    const move = moves.find((candidate) => candidate.target === key);
    const contents = cell.querySelector(".contents");
    contents.replaceChildren();

    if (piece !== ".") drawMarble(contents, piece);
    if (lastLanding.includes(key)) svg("circle", { class: "ring last", r: 45 }, contents);
    if (selected) svg("circle", { class: "ring selected", r: 45 }, contents);
    if (move) drawArrow(contents, move.direction, piece !== ".");

    cell.setAttribute("class", `cell${own ? " selectable" : ""}${move ? " target" : ""}`);
    cell.setAttribute("tabindex", key === focused ? 0 : -1);
    cell.setAttribute("aria-label", describeCell(key, piece, selected, move));
  }

  const goal = MARBLES_TO_WIN ? ` of ${MARBLES_TO_WIN}` : "";
  document.getElementById("captured-player").textContent = state.captured.player + goal;
  document.getElementById("captured-ai").textContent = state.captured.ai + goal;
  document.querySelector("#new-game button").classList.toggle("primary", state.gameOver);
  renderStatus();
  renderHistory();
}

function drawArrow(parent, direction, isPush) {
  // On a push the arrow sits at the marble's edge, so the marble stays visible.
  const shift = isPush ? -44 : 0;
  const { x, y } = cellCentre(direction.join());
  const angle = Math.atan2(y, x) * 180 / Math.PI;
  svg("path", {
    class: "arrow", d: "M-26 -9 H2 V-24 L28 0 L2 24 V9 H-26 Z", transform: `rotate(${angle}) translate(${shift} 0)`,
  }, parent);
}

function describeCell(key, piece, selected, move) {
  const names = { ".": "empty", W: "your marble", WK: "your king", B: "black marble", BK: "black king" };
  const parts = [cellName(key), names[piece]];
  if (selected) parts.push("selected");
  if (move) parts.push(`move here ${ARROWS[move.direction.join()]}`);
  return parts.join(", ");
}

function showLanding(key) {
  boardElement.querySelectorAll(".landing").forEach((ring) => ring.remove());
  if (busy || key === null) return;
  const move = movesForSelection().find((candidate) => candidate.target === key);
  for (const landing of move ? move.landing : []) {
    svg("circle", { class: "ring landing", r: 45 }, cells[landing].querySelector(".contents"));
  }
}

function renderStatus(message) {
  if (state.gameOver) {
    turnElement.textContent = { player: "You win", ai: "The AI wins" }[state.winner] ?? "Draw";
    messageElement.textContent = message ?? gameOverReason();
  } else if (state.turn === "ai") {
    turnElement.textContent = "The AI is thinking";
    messageElement.textContent = message ?? "";
  } else {
    turnElement.textContent = "Your turn";
    messageElement.textContent = message ?? selectionHint();
  }
}

function gameOverReason() {
  if (!state.winner) return "There is no legal move left.";
  const loser = state.winner === "player" ? "black" : "white";
  return state.kingCaptured
    ? `The ${loser} king was pushed off the board.`
    : `Six ${loser} marbles were pushed off the board.`;
}

function selectionHint() {
  if (selection.length === 0) {
    const last = state.history.at(-1);
    return last?.captured ? "The AI pushed off one of your marbles." : "Select one to three marbles in a line.";
  }
  if (movesForSelection().length === 0) {
    return selection.length === 3
      ? "These marbles are blocked. Select others."
      : "Blocked as they are. Add a neighbour or select others.";
  }
  return selection.length === 3 ? "Choose an arrow." : "Choose an arrow, or add a neighbour in line.";
}

function renderHistory() {
  historyElement.replaceChildren();
  let row;
  state.history.forEach((move, i) => {
    if (i % 2 === 0) {
      row = historyElement.insertRow();
      row.insertCell().textContent = i / 2 + 1;
    }
    const names = move.group.map((cell) => cellName(String(cell))).join(" ");
    row.insertCell().textContent = `${names} ${ARROWS[move.direction.join()]}${move.captured ? " captures" : ""}`;
  });
  const box = document.getElementById("moves");
  box.scrollTop = box.scrollHeight;
}

// Slide the marbles of the last move, and any they pushed, from where they were.
async function animateLastMove(oldBoard) {
  const { group, direction } = state.history.at(-1);
  const moved = group.map((cell) => step(String(cell), direction));
  let ahead = moved.find((key) => PIECE_SIDE[oldBoard[key]] && !group.map(String).includes(key));
  while (PIECE_SIDE[oldBoard[ahead]]) {
    ahead = step(ahead, direction);
    if (cells[ahead]) moved.push(ahead);
  }
  const { x, y } = cellCentre(direction.join());
  await Promise.all(moved.map((key) =>
    cells[key].querySelector(".marble").animate(
      [{ transform: `translate(${-x}px, ${-y}px)` }, { transform: "none" }],
      { duration: ANIMATION_MS, easing: "ease-out" }
    ).finished
  ));
}

// ── Talking to the server ─────────────────────────────────────

async function post(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value,
    },
    body: JSON.stringify(body),
  });
  if (response.status === 409) {
    // Another tab played on, or the session ended: show what the server has.
    location.reload();
    return new Promise(() => {});
  }
  if (!response.ok) throw new Error(`${url} answered ${response.status}`);
  return response.json();
}

async function play(url, body = {}) {
  busy = true;
  retryButton.hidden = true;
  render();
  try {
    const next = await post(url, body);
    const oldBoard = state.board;
    state = next;
    selection = [];
    render();
    SOUNDS[state.history.at(-1).captured ? "capture" : "move"]();
    await animateLastMove(oldBoard);
  } catch (error) {
    console.error(error);
    busy = false;
    render();
    turnElement.textContent = "Connection problem";
    messageElement.textContent = "The server did not answer. Check that it is running, then try again.";
    retryButton.hidden = false;
    retryButton.onclick = () => play(url, body);
    return;
  }
  busy = false;
  render();
  if (state.gameOver) SOUNDS[state.winner === "player" ? "win" : "lose"]();
  else if (state.turn === "ai") await play(AI_URL);
}

// ── Input ─────────────────────────────────────────────────────

function chooseCell(key) {
  if (busy || state.turn !== "player" || state.gameOver) return;
  focused = key;

  const move = movesForSelection().find((candidate) => candidate.target === key);
  if (move) {
    play(MOVE_URL, { group: move.group, direction: move.direction });
    return;
  }
  if (PIECE_SIDE[state.board[key]] !== "player") {
    SOUNDS.refuse();
    renderStatus(selection.length ? "They cannot move there. Choose an arrow." : "Select your own white marbles first.");
    return;
  }

  if (selection.includes(key)) {
    const rest = selection.filter((other) => other !== key);
    selection = isLine(rest) ? rest : [];
  } else {
    const extended = [...selection, key];
    selection = extended.length <= 3 && isLine(extended) ? extended : [key];
  }
  retryButton.hidden = true;
  SOUNDS.select();
  render();
  showLanding(null);
}

const KEY_STEPS = {
  ArrowRight: [[1, 0]],
  ArrowLeft: [[-1, 0]],
  ArrowUp: [[0, 1], [-1, 1]],
  ArrowDown: [[0, -1], [1, -1]],
};

boardElement.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    chooseCell(focused);
  } else if (event.key === "Escape") {
    selection = [];
    render();
  } else if (KEY_STEPS[event.key]) {
    event.preventDefault();
    // Rows are offset by half a cell; keep to the middle when there is a choice.
    const next = KEY_STEPS[event.key]
      .map((direction) => step(focused, direction))
      .filter((key) => cells[key])
      .sort((a, b) => Math.abs(cellCentre(a).x) - Math.abs(cellCentre(b).x))[0];
    if (!next) return;
    cells[focused].setAttribute("tabindex", -1);
    cells[next].setAttribute("tabindex", 0);
    focused = next;
    cells[next].focus();
  }
});

document.getElementById("new-game").addEventListener("submit", (event) => {
  const underway = state.history.length > 0 && !state.gameOver;
  if (underway && !confirm("Leave this game and start a new one?")) event.preventDefault();
});

buildBoard();
render();
if (state.turn === "ai" && !state.gameOver) play(AI_URL);

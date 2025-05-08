// Board geometry and drawing, shared by the home page and the game page.
// A cell is written "q,r" (axial coordinates), the same key the server uses.
// r is the row, counted from White's side; q runs along the row.

const SVG_NS = "http://www.w3.org/2000/svg";
const CELL = 100;
const ROW_HEIGHT = CELL * Math.sqrt(3) / 2;
const HOLE_RADIUS = 45;
const MARBLE_RADIUS = 42;

const PIECE_SIDE = { W: "player", WK: "player", B: "ai", BK: "ai" };

function parseCell(key) {
  return key.split(",").map(Number);
}

function cellCentre(key) {
  const [q, r] = parseCell(key);
  return { x: CELL * (q + r / 2), y: -ROW_HEIGHT * r };
}

function svg(tag, attributes = {}, parent = null) {
  const element = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  if (parent) parent.append(element);
  return element;
}

function drawPlate(board) {
  board.setAttribute("viewBox", "-505 -440 1010 880");
  board.innerHTML = `
    <defs>
      <radialGradient id="white-marble" cx="38%" cy="32%" r="75%">
        <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#b9c0c7"/>
      </radialGradient>
      <radialGradient id="black-marble" cx="38%" cy="32%" r="75%">
        <stop offset="0" stop-color="#5a636d"/><stop offset="0.6" stop-color="#1b1f24"/>
      </radialGradient>
    </defs>`;
  const width = 500;
  const height = width * Math.sqrt(3) / 2;
  svg("polygon", {
    class: "plate",
    points: `${-width},0 ${-width / 2},${-height} ${width / 2},${-height} `
      + `${width},0 ${width / 2},${height} ${-width / 2},${height}`,
  }, board);
}

function drawMarble(parent, piece) {
  const side = PIECE_SIDE[piece];
  const marble = svg("g", { class: "marble" }, parent);
  svg("circle", { class: side, r: MARBLE_RADIUS }, marble);
  if (piece.endsWith("K")) {
    svg("path", { class: `crown ${side}`, d: "M-22 14 L-26 -14 L-12 -2 L0 -20 L12 -2 L26 -14 L22 14 Z" }, marble);
  }
  return marble;
}

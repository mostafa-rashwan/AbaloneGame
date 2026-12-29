const boards = JSON.parse(document.getElementById("boards").textContent);

for (const [level, pieces] of Object.entries(boards)) {
  const board = document.getElementById(`board-${level}`);
  drawPlate(board);
  for (const [key, piece] of Object.entries(pieces)) {
    const { x, y } = cellCentre(key);
    const cell = svg("g", { transform: `translate(${x} ${y})` }, board);
    svg("circle", { class: "hole", r: HOLE_RADIUS }, cell);
    if (piece !== ".") drawMarble(cell, piece);
  }
}

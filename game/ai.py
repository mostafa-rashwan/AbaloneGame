"""Computer player: iterative-deepening minimax with alpha-beta pruning.

The search always looks from the AI's side: its own turns maximise the score
and the human's turns minimise it.
"""

import random
import time

from .game_engine import BLACK, BLACK_KING, EMPTY, PIECES, WHITE, WHITE_KING, GameEngine

WIN_SCORE = 1_000_000

# root_moves:  how many moves the AI considers for itself (None = all of them)
# branch_cap:  how many of the best-looking moves are searched deeper in the tree
# tolerance:   the AI picks at random among moves this close to the best score
LEVELS = {
    "easy": {"time_limit": 0.4, "max_depth": 2, "root_moves": 8, "branch_cap": 8, "tolerance": 1500},
    "medium": {"time_limit": 0.8, "max_depth": 3, "root_moves": None, "branch_cap": 14, "tolerance": 800},
    "hard": {"time_limit": 1.5, "max_depth": 4, "root_moves": None, "branch_cap": 18, "tolerance": 0},
}

# How a stored score relates to the real one. Alpha-beta stops early, so a
# score can be exact or only a limit on the real value.
EXACT, AT_LEAST, AT_MOST = "exact", "at least", "at most"


def distance(a, b=(0, 0)):
    dq, dr = a[0] - b[0], a[1] - b[1]
    return max(abs(dq), abs(dr), abs(dq + dr))


def _neighbours():
    cells = GameEngine().board
    return {
        (q, r): [(q + dq, r + dr) for dq, dr in GameEngine.DIRECTIONS]
        for q, r in cells
    }


CENTRE_DISTANCE = {coord: distance(coord) for coord in GameEngine().board}
NEIGHBOURS = _neighbours()  # in the order of GameEngine.DIRECTIONS


class OutOfTime(Exception):
    pass


class MinimaxAI:
    CAPTURE_WEIGHT = 10_000
    CENTRE_WEIGHT = {0: 1500, 1: 1200, 2: 900, 3: 300, 4: -600}
    ATTACK_WEIGHT = 200
    COHESION_WEIGHT = 50
    KING_MODE_CAPTURE_WEIGHT = 1000

    def __init__(self, engine):
        self.engine = engine
        self.player = engine.current_player
        self.opponent = BLACK if self.player == WHITE else WHITE

    # ── Choosing a move ───────────────────────────────────────

    def get_ai_move(self, difficulty="hard"):
        """Return the chosen (group, direction), or None if there is no legal move."""
        level = LEVELS[difficulty]
        self.evaluate = {
            "easy": self.evaluate_easy,
            "medium": self.evaluate_king_mode,
            "hard": self.evaluate_board,
        }[difficulty]
        self.branch_cap = level["branch_cap"]
        self.deadline = time.time() + level["time_limit"]
        self.table = {}

        moves = self.engine.get_valid_moves()
        if not moves:
            return None
        if level["root_moves"]:
            random.shuffle(moves)
            moves = moves[:level["root_moves"]]
        moves.sort(key=self._move_priority, reverse=True)

        best_move = moves[0]
        state = self._save()
        for depth in range(1, level["max_depth"] + 1):
            try:
                best_move = self._search_root(moves, depth, level["tolerance"])
            except OutOfTime:
                self._restore(state)
                break
            # Searching the best move first makes the next depth prune more.
            moves.remove(best_move)
            moves.insert(0, best_move)
        return best_move

    def _search_root(self, moves, depth, tolerance):
        best = float("-inf")
        scored = []
        for move in moves:
            state = self._save()
            self._play(move)
            # Keeping alpha a tolerance below the best score makes every score
            # inside the tolerance exact, so near-equal moves compare fairly.
            score = self._alphabeta(depth - 1, best - tolerance, float("inf"), False)
            self._restore(state)
            scored.append((move, score))
            best = max(best, score)

        if tolerance:
            return random.choice([move for move, score in scored if score > best - tolerance])
        return next(move for move, score in scored if score == best)

    def _alphabeta(self, depth, alpha, beta, maximizing):
        if self.engine.get_winner():
            # The remaining depth is added so that a quicker win scores higher.
            score = self.evaluate()
            return score + depth if score > 0 else score - depth
        if depth == 0:
            return self.evaluate()
        if time.time() >= self.deadline:
            raise OutOfTime

        key = self._position_key()
        if key in self.table:
            stored_depth, bound, score = self.table[key]
            if stored_depth == depth and (
                bound == EXACT
                or (bound == AT_LEAST and score >= beta)
                or (bound == AT_MOST and score <= alpha)
            ):
                return score

        moves = self.engine.get_valid_moves()
        if not moves:
            return self.evaluate()
        moves.sort(key=self._move_priority, reverse=True)

        low, high = alpha, beta
        best = float("-inf") if maximizing else float("inf")
        for move in moves[:self.branch_cap]:
            state = self._save()
            self._play(move)
            score = self._alphabeta(depth - 1, low, high, not maximizing)
            self._restore(state)
            if maximizing:
                best = max(best, score)
                low = max(low, best)
            else:
                best = min(best, score)
                high = min(high, best)
            if low >= high:
                break

        bound = AT_MOST if best <= alpha else AT_LEAST if best >= beta else EXACT
        self.table[key] = (depth, bound, best)
        return best

    # ── Trying moves and taking them back ─────────────────────

    def _save(self):
        engine = self.engine
        return (
            dict(engine.board), engine.white_out, engine.black_out,
            engine.white_king_out, engine.black_king_out, engine.current_player,
        )

    def _restore(self, state):
        engine = self.engine
        (
            board, engine.white_out, engine.black_out,
            engine.white_king_out, engine.black_king_out, engine.current_player,
        ) = state
        engine.board = dict(board)

    def _play(self, move):
        self.engine.apply_group_move(*move)

    def _position_key(self):
        # The cells are always stored in the same order, so the pieces are enough.
        # Captured marbles are the ones missing from the board.
        return tuple(self.engine.board.values()), self.engine.current_player

    # ── Move ordering ─────────────────────────────────────────

    def _move_priority(self, move):
        """Guess how good a move is, so that the search tries strong moves first."""
        group, direction = move
        engine = self.engine
        board = engine.board
        player = engine.current_player
        inline = engine.is_inline(engine.get_group_axis(group), direction)

        priority = 0
        if inline:
            priority += 50_100 if len(group) == 3 else 10_100
            if len(group) > 1:
                priority += self._push_priority(group, direction, player)

        weights = self.CENTRE_WEIGHT
        gain = 0
        for coord in group:
            target = engine.add(coord, direction)
            gain += weights[CENTRE_DISTANCE[target]] - weights[CENTRE_DISTANCE[coord]]
        return priority + max(gain, 0) * 10 // 3

    def _push_priority(self, group, direction, player):
        engine = self.engine
        pushed = engine.get_line_from(engine.get_group_head(group, direction), direction)
        if not pushed:
            return 0
        if not engine.in_bounds(engine.add(pushed[-1], direction)):
            return 10_000_000
        priority = 500_000
        for coord in pushed:
            priority += {4: 200_000, 3: 80_000}.get(CENTRE_DISTANCE[coord], 0)
            free = sum(engine.board.get(cell) == EMPTY for cell in NEIGHBOURS[coord])
            if free <= 2:
                priority += 100_000
        return priority

    # ── Evaluation: positive is good for the AI ───────────────

    def _captures_ahead(self):
        engine = self.engine
        lost = {WHITE: engine.white_out, BLACK: engine.black_out}
        return lost[self.opponent] - lost[self.player]

    def _result(self):
        """Score of a finished game, or None while it is still open."""
        winner = self.engine.get_winner()
        if winner is None:
            return None
        return WIN_SCORE if winner == self.player else -WIN_SCORE

    def evaluate_board(self):
        """Captured marbles, control of the centre, attacking lines and cohesion."""
        result = self._result()
        if result is not None:
            return result

        # Holding the centre matters most early on, attacking matters most late.
        captured = self.engine.white_out + self.engine.black_out
        if captured < 4:
            centre_scale, attack_scale = 1.4, 0.8
        elif captured < 10:
            centre_scale, attack_scale = 1.0, 1.0
        else:
            centre_scale, attack_scale = 0.6, 1.4

        own_centre, own_attack, own_cohesion = self._position_terms(self.player)
        opp_centre, opp_attack, opp_cohesion = self._position_terms(self.opponent)
        return (
            self._captures_ahead() * self.CAPTURE_WEIGHT
            + int((own_centre - opp_centre) * centre_scale)
            + int(own_attack * attack_scale)
            - int(opp_attack * attack_scale)
            + own_cohesion - opp_cohesion
        )

    def _position_terms(self, player):
        board = self.engine.board
        own = PIECES[player]
        theirs = PIECES[BLACK if player == WHITE else WHITE]
        centre = attack = pairs = 0
        for coord, piece in board.items():
            if piece not in own:
                continue
            centre += self.CENTRE_WEIGHT[CENTRE_DISTANCE[coord]]
            for (q, r), (dq, dr) in zip(NEIGHBOURS[coord], GameEngine.DIRECTIONS):
                if board.get((q, r)) not in own:
                    continue
                pairs += 1
                # Two or three in a row facing an opponent can push it.
                second = board.get((q + dq, r + dr))
                if second in theirs:
                    attack += self.ATTACK_WEIGHT
                elif second in own and board.get((q + 2 * dq, r + 2 * dr)) in theirs:
                    attack += self.ATTACK_WEIGHT * 2
        # Each touching pair was counted from both of its ends.
        return centre, attack // 2, pairs // 2 * self.COHESION_WEIGHT

    def evaluate_easy(self):
        """Only captured marbles, blurred by noise so that the AI makes mistakes."""
        result = self._result()
        if result is not None:
            return result
        return self._captures_ahead() * self.CAPTURE_WEIGHT + random.randint(-800, 800)

    def evaluate_king_mode(self):
        """King safety: keep ours central, drive theirs outwards and surround it."""
        result = self._result()
        if result is not None:
            return result

        board = self.engine.board
        own = PIECES[self.player]
        kings = {piece: coord for coord, piece in board.items() if piece in (WHITE_KING, BLACK_KING)}
        own_king, their_king = kings[own[1]], kings[PIECES[self.opponent][1]]

        # Captures do not win here, but the marbles are the king's defence.
        score = self._captures_ahead() * self.KING_MODE_CAPTURE_WEIGHT
        score += CENTRE_DISTANCE[their_king] * 700 - CENTRE_DISTANCE[own_king] * 600
        for coord, piece in board.items():
            if piece == EMPTY:
                continue
            centrality = (4 - CENTRE_DISTANCE[coord]) * 30
            if piece in own:
                score += centrality
                gap = distance(coord, their_king)
                if gap <= 3:
                    score += 150 // gap
            else:
                score -= centrality
        return score + random.randint(-200, 200)

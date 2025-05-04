"""Computer player: iterative-deepening minimax with alpha-beta pruning."""

import random
import time

from .game_engine import BLACK, BLACK_KING, EMPTY, WHITE, WHITE_KING


class MinimaxAI:
    def __init__(self, engine):
        self.engine = engine
        self.player = engine.current_player

    _CAPTURE_W   = 10_000
    _CENTER_MULT =    300
    _CENTER_W    = {0: 5, 1: 4, 2: 3, 3: 1, 4: -2}
    _ATTACK_W    =    200
    _COHESION_W  =     50

    _PHASE_MID  = 4
    _PHASE_LATE = 10

    _DIST_CACHE: dict = {}

    @classmethod
    def _build_dist_cache(cls):
        for q in range(-4, 5):
            for r in range(-4, 5):
                if -4 <= q + r <= 4:
                    cls._DIST_CACHE[(q, r)] = max(abs(q), abs(r), abs(-q - r))
    
    @staticmethod
    def _hex_dist(coord):
        return MinimaxAI._DIST_CACHE.get(
            coord, max(abs(coord[0]), abs(coord[1]), abs(-coord[0] - coord[1]))
        )

    def _game_phase(self):
        total_out = self.engine.white_out + self.engine.black_out
        if total_out < self._PHASE_MID:
            return "early"
        if total_out < self._PHASE_LATE:
            return "mid"
        return "late"

    def _board_hash(self):
        return (
            frozenset((k, v) for k, v in self.engine.board.items() if v != EMPTY),
            self.engine.white_out,
            self.engine.black_out,
            self.engine.white_king_out,
            self.engine.black_king_out,
            self.engine.current_player,
        )


    def _make_move(self, group, direction):
        old_wo  = self.engine.white_out
        old_bo  = self.engine.black_out
        old_wko = self.engine.white_king_out
        old_bko = self.engine.black_king_out
        old_player = self.engine.current_player

        player   = self.engine.current_player
        opponent = BLACK if player == WHITE else WHITE

        axis   = self.engine.get_group_axis(group)
        inline = (axis is None or direction == axis or direction == self.engine.opposite_direction(axis))

        touched = set(group)
        for coord in group:
            touched.add(self.engine.add(coord, direction))
        if inline:
            head = self.engine.get_group_head(group, direction)
            ptr  = self.engine.add(head, direction)
            while ptr in self.engine.board and self.engine.board.get(ptr) not in (EMPTY, None):
                touched.add(ptr)
                touched.add(self.engine.add(ptr, direction))
                ptr = self.engine.add(ptr, direction)

        changed = [(c, self.engine.board.get(c, EMPTY)) for c in touched if c in self.engine.board]

        self.engine.apply_group_move(group, direction, switch=True)

        return (changed, old_wo, old_bo, old_wko, old_bko, old_player)

    def _undo_move(self, undo_record):
        changed, old_wo, old_bo, old_wko, old_bko, old_player = undo_record
        for coord, value in changed:
            self.engine.board[coord] = value
        self.engine.white_out      = old_wo
        self.engine.black_out      = old_bo
        self.engine.white_king_out = old_wko
        self.engine.black_king_out = old_bko
        self.engine.current_player = old_player


    def evaluate_board(self, player=None):
        player   = player or self.engine.current_player
        opponent = BLACK if player == WHITE else WHITE
        winner   = self.engine.get_winner()
        if winner:
            return 1_000_000 if winner == player else -1_000_000
        phase    = self._game_phase()

        if phase == "early":
            center_scale, attack_scale = 1.4, 0.8
        elif phase == "mid":
            center_scale, attack_scale = 1.0, 1.0
        else:
            center_scale, attack_scale = 0.6, 1.4

        score = 0

        my_lost  = self.engine.black_out if player == BLACK else self.engine.white_out
        opp_lost = self.engine.white_out if player == BLACK else self.engine.black_out
        score += (opp_lost - my_lost) * self._CAPTURE_W

        board    = self.engine.board
        dist_c   = self._DIST_CACHE
        cw       = self._CENTER_W
        cm       = self._CENTER_MULT
        center_score = 0
        for coord, piece in board.items():
            if piece == EMPTY:
                continue
            w = cw.get(dist_c.get(coord, 4), -2) * cm
            if self.engine._belongs_to(piece, player):
                center_score += w
            else:
                center_score -= w
        score += int(center_score * center_scale)

        score += int(self._attack_score(player, opponent) * attack_scale)
        score -= int(self._attack_score(opponent, player) * attack_scale)

        score += self._cohesion_score(player)
        score -= self._cohesion_score(opponent)

        return score

    def evaluate_board_easy(self, player=None):
        player   = player or self.engine.current_player
        my_lost  = self.engine.black_out if player == BLACK else self.engine.white_out
        opp_lost = self.engine.white_out if player == BLACK else self.engine.black_out
        score = (opp_lost - my_lost) * self._CAPTURE_W
        score += random.randint(-800, 800)
        return score

    def evaluate_board_medium(self, player=None):
        player      = player or self.engine.current_player
        player_king = WHITE_KING if player == WHITE else BLACK_KING
        opp_king    = BLACK_KING if player == WHITE else WHITE_KING

        if self.engine.white_king_out:
            return -1_000_000 if player == WHITE else 1_000_000
        if self.engine.black_king_out:
            return  1_000_000 if player == WHITE else -1_000_000

        my_king_pos = opp_king_pos = None
        for coord, piece in self.engine.board.items():
            if piece == player_king: my_king_pos  = coord
            elif piece == opp_king:  opp_king_pos = coord

        score = 0

        if my_king_pos:
            score -= self._hex_dist(my_king_pos) * 600

        if opp_king_pos:
            score += self._hex_dist(opp_king_pos) * 700

        if opp_king_pos:
            oq, orr = opp_king_pos
            for coord, piece in self.engine.board.items():
                if piece == EMPTY or not self.engine._belongs_to(piece, player):
                    continue
                d = max(abs(coord[0]-oq), abs(coord[1]-orr),
                        abs((-coord[0]-coord[1])-(-oq-orr)))
                if d <= 3:
                    score += 150 // max(d, 1)

        for coord, piece in self.engine.board.items():
            if piece == EMPTY: continue
            d = self._hex_dist(coord)
            if self.engine._belongs_to(piece, player): score += (4 - d) * 30
            else:                               score -= (4 - d) * 30

        score += random.randint(-200, 200)
        return score

    def _edge_kill_bonus(self, move):
        group, direction = move
        player = self.engine.current_player
        opponent = BLACK if player == WHITE else WHITE

        head = self.engine.get_group_head(group, direction)
        next_cell = self.engine.add(head, direction)

        if self.engine.get_piece(next_cell) != opponent:
            return 0

        opp_line = self.engine.get_line_from(head, direction)
        if not opp_line:
            return 0

        score = 0

        for c in opp_line:
            dist = max(abs(c[0]), abs(c[1]), abs(-c[0]-c[1]))

            if dist == 4:
                score += 200_000
            elif dist == 3:
                score += 80_000

            empty_neighbors = 0
            for d in self.engine.DIRECTIONS:
                n = self.engine.add(c, d)
                if self.engine.in_bounds(n) and self.engine.get_piece(n) == EMPTY:
                    empty_neighbors += 1

            if empty_neighbors <= 2:
                score += 100_000

        return score
    
    def _attack_score(self, attacker, defender):
        score = 0
        board = self.engine.board
        add   = self.engine.add
        for coord, piece in board.items():
            if piece != attacker:
                continue
            for direction in self.engine.DIRECTIONS:
                n1 = add(coord, direction)
                p1 = board.get(n1)
                if p1 == attacker:
                    n2 = add(n1, direction)
                    p2 = board.get(n2)
                    if p2 == defender:
                        score += self._ATTACK_W
                    elif p2 == attacker:
                        n3 = add(n2, direction)
                        if board.get(n3) == defender:
                            score += self._ATTACK_W * 2
        return score // 2

    def _cohesion_score(self, player):
        score     = 0
        board     = self.engine.board
        add       = self.engine.add
        half_dirs = self.engine.DIRECTIONS[:3]
        for coord, piece in board.items():
            if piece != player:
                continue
            for direction in half_dirs:
                if board.get(add(coord, direction)) == player:
                    score += self._COHESION_W
        return score


    def _move_priority(self, move):
        group, direction = move
        player   = self.engine.current_player
        opponent = BLACK if player == WHITE else WHITE
        board    = self.engine.board

        axis   = self.engine.get_group_axis(group)
        inline = (axis is None or direction == axis or direction == self.engine.opposite_direction(axis))

        push_score = 0
        if inline and len(group) >= 2:
            head      = self.engine.get_group_head(group, direction)
            next_cell = self.engine.add(head, direction)
            if board.get(next_cell) == opponent:
                opp_line = self.engine.get_line_from(head, direction)
                after    = self.engine.add(opp_line[-1], direction) if opp_line else None
                if after is not None and after not in board:
                    push_score = 10_000_000
                else:
                    push_score = 500_000
                    
        size_bonus = (50_000 if len(group) == 3 else 10_000) if inline else 0

        dist_c = self._DIST_CACHE
        cw     = self._CENTER_W
        center_delta = 0
        for coord in group:
            dest = self.engine.add(coord, direction)
            if dest in board:
                center_delta += cw.get(dist_c.get(dest, 4), -2) - cw.get(dist_c.get(coord, 4), -2)
        center_bonus = max(center_delta, 0) * 1_000

        inline_bonus = 100 if inline else 0
        edge_bonus = self._edge_kill_bonus(move)
        return push_score + edge_bonus + size_bonus + center_bonus + inline_bonus

    def get_ai_move(self, difficulty="hard"):
        valid_moves = self.engine.get_valid_moves(self.engine.current_player)
        if not valid_moves:
            return None

        if difficulty == "hard":
            for move in valid_moves:
                group, direction = move
                player   = self.engine.current_player
                opponent = BLACK if player == WHITE else WHITE
                axis   = self.engine.get_group_axis(group)
                inline = (axis is None
                        or direction == axis
                        or direction == self.engine.opposite_direction(axis))
                if not inline or len(group) < 2:
                    continue
                head      = self.engine.get_group_head(group, direction)
                next_cell = self.engine.add(head, direction)
                if self.engine.get_piece(next_cell) != opponent:
                    continue
                opp_line = self.engine.get_line_from(head, direction)
                if not opp_line:
                    continue
                after = self.engine.add(opp_line[-1], direction)
                if after not in self.engine.board:
                    return move

            time_limit = 1.5
            max_depth  = 4
            branch_cap = 18
            eval_fn    = self.evaluate_board

        elif difficulty == "easy":
            time_limit = 0.4
            max_depth  = 2
            branch_cap = 8
            eval_fn    = self.evaluate_board_easy

        elif difficulty == "medium":
            time_limit = 0.8
            max_depth  = 3
            branch_cap = 14
            eval_fn    = self.evaluate_board_medium

        if difficulty == "hard":
            ordered = sorted(valid_moves, key=self._move_priority, reverse=True)
        else:
            ordered = list(valid_moves)
            random.shuffle(ordered)
        ordered = ordered[:branch_cap]

        best_move  = ordered[0]
        deadline   = time.time() + time_limit
        tt         = {}

        for depth in range(1, max_depth + 1):
            if time.time() >= deadline:
                break

            iter_best_score  = float("-inf")
            iter_best_move   = best_move
            iter_move_scores = []
            alpha            = float("-inf")
            beta             = float("inf")
            opponent         = BLACK if self.engine.current_player == WHITE else WHITE

            for move in ordered:
                if time.time() >= deadline:
                    break
                undo = self._make_move(move[0], move[1])
                score = self._alphabeta(
                    depth - 1, opponent, alpha, beta, False,
                    deadline, tt, branch_cap, eval_fn    # ← eval_fn passed here
                )
                self._undo_move(undo)

                iter_move_scores.append((move, score))
                if score > iter_best_score:
                    iter_best_score = score
                    iter_best_move  = move
                alpha = max(alpha, iter_best_score)
                if beta <= alpha:
                    break

            if time.time() < deadline or depth == 1:
                if difficulty in ("easy", "medium") and iter_move_scores:
                    threshold   = 800 if difficulty == "medium" else 1500
                    close_moves = [m for m, s in iter_move_scores
                                   if s >= iter_best_score - threshold]
                    best_move = random.choice(close_moves) if close_moves else iter_best_move
                else:
                    best_move = iter_best_move

            if difficulty == "hard" and iter_best_move in ordered:
                ordered.remove(iter_best_move)
                ordered.insert(0, iter_best_move)

        return best_move

    def _alphabeta(self, depth, player, alpha, beta, maximizing,
                   deadline, tt, branch_cap, eval_fn=None):
        if eval_fn is None:
            eval_fn = self.evaluate_board

        if self.engine.is_game_over():
            return eval_fn(self.player)
        if depth == 0:
            return eval_fn(self.player)

        if time.time() >= deadline:
            return eval_fn(self.player)

        key = self._board_hash()
        if key in tt:
            cached_depth, cached_score = tt[key]
            if cached_depth >= depth:
                return cached_score

        valid_moves = self.engine.get_valid_moves(player)
        if not valid_moves:
            return eval_fn(self.player)

        if depth >= 2:
            ordered = sorted(valid_moves, key=self._move_priority, reverse=True)
        else:
            ordered = valid_moves
        ordered = ordered[:branch_cap]

        opponent = BLACK if player == WHITE else WHITE

        if maximizing:
            value = float("-inf")
            for move in ordered:
                undo  = self._make_move(move[0], move[1])
                value = max(
                    value,
                    self._alphabeta(depth - 1, opponent, alpha, beta, False,
                                    deadline, tt, branch_cap, eval_fn)
                )
                self._undo_move(undo)
                alpha = max(alpha, value)
                if alpha >= beta:
                    break
        else:
            value = float("inf")
            for move in ordered:
                undo  = self._make_move(move[0], move[1])
                value = min(
                    value,
                    self._alphabeta(depth - 1, opponent, alpha, beta, True,
                                    deadline, tt, branch_cap, eval_fn)
                )
                self._undo_move(undo)
                beta = min(beta, value)
                if beta <= alpha:
                    break

        tt[key] = (depth, value)
        return value


MinimaxAI._build_dist_cache()

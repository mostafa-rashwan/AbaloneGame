from copy import deepcopy

EMPTY = "."
WHITE = "W"
BLACK = "B"
WHITE_KING = "WK"   
BLACK_KING = "BK"   


class GameEngine:
    DIRECTIONS = [
        (1, 0),
        (-1, 0),
        (0, 1),
        (0, -1),
        (1, -1),
        (-1, 1),
    ]

    def __init__(self, mode="standard"):
        self.mode = mode
        if mode == "king":
            self.board = self.initialize_board_medium()
        elif mode == "hard":
            self.board = self.initialize_board_hard()
        else:
            self.board = self.initialize_board()
        self.white_out = 0
        self.black_out = 0
        self.white_king_out = False
        self.black_king_out = False
        self.current_player = WHITE

    # =========================
    # 1. Initialize Board
    # =========================
    def initialize_board(self):
        board = {}

        for q in range(-4, 5):
            for r in range(-4, 5):
                if -4 <= q + r <= 4:
                    board[(q, r)] = EMPTY

        white_positions = [
            *((q, -4) for q in range(0, 5)),
            *((q, -3) for q in range(-1, 5)),
            (0, -2), (1, -2), (2, -2),
        ]

        black_positions = [
            *((q, 4) for q in range(-4, 1)),
            *((q, 3) for q in range(-4, 2)),
            (-2, 2), (-1, 2), (0, 2),
        ]

        for coord in white_positions:
            if coord in board:
                board[coord] = WHITE

        for coord in black_positions:
            if coord in board:
                board[coord] = BLACK

        return board

    def initialize_board_hard(self):
        board = self.initialize_board()
        if (0, -2) in board: board[(0, -2)] = WHITE_KING
        if (0,  2) in board: board[(0,  2)] = BLACK_KING
        return board

    def initialize_board_medium(self):
        board = {}
        for q in range(-4, 5):
            for r in range(-4, 5):
                if -4 <= q + r <= 4:
                    board[(q, r)] = EMPTY
        for c in [(0,-4),(1,-4),(2,-4),(-1,-3),(0,-3),(1,-3)]:
            if c in board: board[c] = WHITE
        for c in [(-2,4),(-1,4),(0,4),(-1,3),(0,3),(1,3)]:
            if c in board: board[c] = BLACK
        if (0,-2) in board: board[(0,-2)] = WHITE_KING
        if (0, 2) in board: board[(0, 2)] = BLACK_KING
        return board

    # =========================
    # 2. Serialization
    # =========================
    def clone(self):
        return deepcopy(self)

    def serialize_state(self):
        return {
            "board": {f"{q},{r}": value for (q, r), value in self.board.items()},
            "white_out": self.white_out,
            "black_out": self.black_out,
            "white_king_out": self.white_king_out,
            "black_king_out": self.black_king_out,
            "mode": self.mode,
            "current_player": self.current_player,
        }

    @classmethod
    def load_state(cls, data):
        engine = cls(mode=data.get("mode", "standard"))
        engine.board = {
            tuple(map(int, coord.split(","))): value
            for coord, value in data["board"].items()
        }
        engine.white_out = data["white_out"]
        engine.black_out = data["black_out"]
        engine.white_king_out = data.get("white_king_out", False)
        engine.black_king_out = data.get("black_king_out", False)
        engine.current_player = data["current_player"]
        return engine

    # =========================
    # 3. Board Utilities
    # =========================
    def in_bounds(self, coord):
        return coord in self.board

    def get_piece(self, coord):
        return self.board.get(coord, None)

    def set_piece(self, coord, value):
        self.board[coord] = value

    def add(self, coord, direction):
        return coord[0] + direction[0], coord[1] + direction[1]

    def opposite_direction(self, direction):
        return -direction[0], -direction[1]

    def direction_between(self, source, target):
        delta = (target[0] - source[0], target[1] - source[1])
        if delta in self.DIRECTIONS:
            return delta
        return None

    def _belongs_to(self, piece, player):
        if player == WHITE: return piece in (WHITE, WHITE_KING)
        return piece in (BLACK, BLACK_KING)

    def is_same_player(self, coord, player):
        return self.in_bounds(coord) and self._belongs_to(self.get_piece(coord), player)

    def get_group_axis(self, group):
        if len(group) < 2:
            return None
        for direction in self.DIRECTIONS:
            candidate = sorted(
                group,
                key=lambda c: (c[0] * direction[0] + c[1] * direction[1], c[0], c[1])
            )
            if all(
                self.add(candidate[i], direction) == candidate[i + 1]
                for i in range(len(candidate) - 1)
            ):
                return direction
        return None

    def get_group_head(self, group, direction):
        return max(group, key=lambda c: c[0] * direction[0] + c[1] * direction[1])

    def get_line_from(self, coord, direction):
        line = []
        pointer = self.add(coord, direction)
        while self.in_bounds(pointer) and self.get_piece(pointer) != EMPTY:
            line.append(pointer)
            pointer = self.add(pointer, direction)
        return line

    # =========================
    # 4. Move Validation
    # =========================
    def is_valid_group_move(self, group, direction, player=None):
        player = player or self.current_player
        group = tuple(sorted(tuple(coord) for coord in group))
        if not (1 <= len(group) <= 3):
            return False
        if any(not self.is_same_player(coord, player) for coord in group):
            return False
        axis = self.get_group_axis(group)
        if len(group) > 1 and axis is None:
            return False
        if direction not in self.DIRECTIONS:
            return False
        inline = axis is None or direction == axis or direction == self.opposite_direction(axis)
        if inline:
            return self._can_inline_move(group, direction, player)
        return self._can_lateral_move(group, direction)

    def _can_lateral_move(self, group, direction):
        for coord in group:
            target = self.add(coord, direction)
            if not self.in_bounds(target) or self.get_piece(target) != EMPTY:
                return False
        return True

    def _can_inline_move(self, group, direction, player):
        head = self.get_group_head(group, direction)
        next_coord = self.add(head, direction)
        if not self.in_bounds(next_coord):
            return False
        next_piece = self.get_piece(next_coord)
        if next_piece == EMPTY:
            return True
        if self._belongs_to(next_piece, player):
            return False
        opponents = self.get_line_from(head, direction)
        if len(opponents) >= len(group):
            return False
        if any(self._belongs_to(self.get_piece(coord), player) for coord in opponents):
            return False
        after_line = self.add(opponents[-1], direction)
        return not self.in_bounds(after_line) or self.get_piece(after_line) == EMPTY

    # =========================
    # 5. Move Application
    # =========================
    def apply_group_move(self, group, direction, player=None, switch=True):
        player = player or self.current_player
        if not self.is_valid_group_move(group, direction, player):
            return False
        group = tuple(sorted(tuple(coord) for coord in group))
        axis = self.get_group_axis(group)
        inline = axis is None or direction == axis or direction == self.opposite_direction(axis)
        if inline:
            self._apply_inline_move(group, direction, player)
        else:
            self._apply_lateral_move(group, direction)
        if switch:
            self.switch_player()
        return True

    def _apply_lateral_move(self, group, direction):
        pieces = [self.get_piece(coord) for coord in group]
        for coord in group:
            self.set_piece(coord, EMPTY)
        for coord, piece in zip(group, pieces):
            self.set_piece(self.add(coord, direction), piece)

    def _apply_inline_move(self, group, direction, player):
        head = self.get_group_head(group, direction)
        opponents = self.get_line_from(head, direction)
        if opponents:
            after_line = self.add(opponents[-1], direction)
            if self.in_bounds(after_line):
                for coord in reversed(opponents):
                    self.set_piece(self.add(coord, direction), self.get_piece(coord))
            else:
                last = opponents[-1]
                last_piece = self.get_piece(last)
                if last_piece == WHITE_KING: self.white_king_out = True
                elif last_piece == BLACK_KING: self.black_king_out = True
                self.set_piece(last, EMPTY)

                if player == WHITE:
                    self.black_out += 1
                else:
                    self.white_out += 1

                remaining = opponents[:-1]
                for coord in reversed(remaining):
                    self.set_piece(self.add(coord, direction), self.get_piece(coord))
                    self.set_piece(coord, EMPTY)
        sorted_grp = sorted(
            group,
            key=lambda c: c[0] * direction[0] + c[1] * direction[1],
            reverse=True
        )
        piece_map = {c: self.get_piece(c) for c in sorted_grp}
        for coord in sorted_grp:
            self.set_piece(coord, EMPTY)
            self.set_piece(self.add(coord, direction), piece_map[coord])

    # =========================
    # 6. Move Generation
    # =========================
    def get_valid_groups(self, player=None):
        player = player or self.current_player
        groups = set()
        for coord, piece in self.board.items():
            if not self._belongs_to(piece, player):
                continue
            groups.add((coord,))
            for direction in self.DIRECTIONS:
                second = self.add(coord, direction)
                if self._belongs_to(self.get_piece(second), player):
                    groups.add(tuple(sorted((coord, second))))
                    third = self.add(second, direction)
                    if self._belongs_to(self.get_piece(third), player):
                        groups.add(tuple(sorted((coord, second, third))))
        return [tuple(group) for group in groups]

    def get_valid_moves(self, player=None):
        player = player or self.current_player
        moves = []
        for group in self.get_valid_groups(player):
            for direction in self.DIRECTIONS:
                if self.is_valid_group_move(group, direction, player):
                    moves.append((group, direction))
        return moves

    # =========================
    # 7. Game Over / Winner
    # =========================
    def is_game_over(self):
        if self.mode == "king":
            return (
                self.white_king_out
                or self.black_king_out
                or not bool(self.get_valid_moves(self.current_player))
            )

        if self.mode == "hard":
            return (
                self.white_out >= 6
                or self.black_out >= 6
                or self.white_king_out
                or self.black_king_out
                or not bool(self.get_valid_moves(self.current_player))
            )

        return (
            self.white_out >= 6
            or self.black_out >= 6
            or not bool(self.get_valid_moves(self.current_player))
        )

    def get_winner(self):
        if self.mode == "king":
            if self.white_king_out: return BLACK
            if self.black_king_out: return WHITE
            return None

        if self.mode == "hard":
            if self.white_out >= 6 or self.white_king_out: return BLACK
            if self.black_out >= 6 or self.black_king_out: return WHITE
            return None

        if self.white_out >= 6: return BLACK
        if self.black_out >= 6: return WHITE
        return None

    def switch_player(self):
        self.current_player = BLACK if self.current_player == WHITE else WHITE

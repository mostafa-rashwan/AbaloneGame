from django.test import SimpleTestCase

from .ai import MinimaxAI
from .game_engine import BLACK, BLACK_KING, EMPTY, WHITE, WHITE_KING, GameEngine

EAST = (1, 0)
WEST = (-1, 0)
NORTH_WEST = (-1, 1)


def position(pieces, mode="standard", player=WHITE):
    """An engine holding only the given {(q, r): piece} marbles."""
    engine = GameEngine(mode)
    engine.board = dict.fromkeys(engine.board, EMPTY)
    engine.board.update(pieces)
    engine.current_player = player
    return engine


def row(text, start=-4):
    """Marbles on the middle row, read from its left edge: "WWB" or "..WB"."""
    return {(start + i, 0): piece for i, piece in enumerate(text) if piece != "."}


class SetupTests(SimpleTestCase):
    def count(self, engine, *pieces):
        return sum(piece in pieces for piece in engine.board.values())

    def test_board_has_61_cells_and_the_right_marbles_per_mode(self):
        for mode, marbles, kings in [("standard", 14, 0), ("king", 6, 1), ("hard", 13, 1)]:
            with self.subTest(mode=mode):
                engine = GameEngine(mode)
                self.assertEqual(len(engine.board), 61)
                self.assertEqual(self.count(engine, WHITE), marbles)
                self.assertEqual(self.count(engine, BLACK), marbles)
                self.assertEqual(self.count(engine, WHITE_KING), kings)
                self.assertEqual(self.count(engine, BLACK_KING), kings)

    def test_opening_position_has_44_moves(self):
        self.assertEqual(len(GameEngine().get_valid_moves()), 44)

    def test_state_survives_a_round_trip_through_the_session(self):
        engine = GameEngine("hard")
        engine.apply_group_move(((0, -3), (0, -2)), (0, 1))
        self.assertEqual(
            GameEngine.load_state(engine.serialize_state()).serialize_state(),
            engine.serialize_state(),
        )


class PushTests(SimpleTestCase):
    def test_push_is_legal_only_when_outnumbering_with_room_behind(self):
        cases = {
            "WB.": False,
            "WWB.": True,
            "WWBB.": False,
            "WWWBB.": True,
            "WWWBBB.": False,
            "WWWB.B": True,
        }
        for line, legal in cases.items():
            with self.subTest(line=line):
                engine = position(row(line))
                size = len(line) - len(line.lstrip("W"))
                group = tuple((-4 + i, 0) for i in range(size))
                self.assertEqual(engine.is_valid_group_move(group, EAST), legal)

    def test_own_marble_behind_the_opponent_blocks_the_push(self):
        engine = position(row("WWWBW."))
        self.assertFalse(engine.is_valid_group_move(((-4, 0), (-3, 0), (-2, 0)), EAST))

    def test_own_marble_on_the_edge_cannot_be_pushed_off(self):
        engine = position(row("WWWBW", start=0))
        self.assertFalse(engine.apply_group_move(((0, 0), (1, 0), (2, 0)), EAST))
        self.assertEqual((engine.white_out, engine.black_out), (0, 0))

    def test_push_shifts_every_marble_in_the_line(self):
        engine = position(row("WWWBB."))
        engine.apply_group_move(((-4, 0), (-3, 0), (-2, 0)), EAST)
        self.assertEqual("".join(engine.board[(q, 0)] for q in range(-4, 2)), ".WWWBB")

    def test_pushing_off_the_edge_captures_one_marble(self):
        engine = position(row("WWWBB", start=0))
        engine.apply_group_move(((0, 0), (1, 0), (2, 0)), EAST)
        self.assertEqual("".join(engine.board[(q, 0)] for q in range(5)), ".WWWB")
        self.assertEqual((engine.black_out, engine.white_out), (1, 0))

    def test_a_marble_cannot_leave_the_board_by_itself(self):
        engine = position(row("WW"))
        self.assertFalse(engine.is_valid_group_move(((-4, 0), (-3, 0)), WEST))


class GroupTests(SimpleTestCase):
    def test_sideways_move_needs_every_target_empty(self):
        group = ((-1, 0), (0, 0), (1, 0))
        engine = position(dict.fromkeys(group, WHITE))
        self.assertTrue(engine.is_valid_group_move(group, NORTH_WEST))
        engine.board[(0, 1)] = BLACK
        self.assertFalse(engine.is_valid_group_move(group, NORTH_WEST))

    def test_only_a_straight_unbroken_line_of_own_marbles_can_move(self):
        engine = position({**row("WWWW.W"), (-3, 1): WHITE, (0, 2): BLACK})
        invalid = {
            "four marbles": ((-4, 0), (-3, 0), (-2, 0), (-1, 0)),
            "gap": ((-1, 0), (1, 0)),
            "bent": ((-4, 0), (-3, 0), (-3, 1)),
            "same marble twice": ((1, 0), (1, 0)),
            "opponent": ((0, 2),),
            "empty cell": ((0, 0),),
            "nothing": (),
        }
        for name, group in invalid.items():
            for direction in GameEngine.DIRECTIONS:
                with self.subTest(name, direction=direction):
                    self.assertFalse(engine.is_valid_group_move(group, direction))


class WinTests(SimpleTestCase):
    def test_sixth_capture_wins_except_in_king_mode(self):
        for mode, winner in [("standard", WHITE), ("hard", WHITE), ("king", None)]:
            with self.subTest(mode=mode):
                engine = position(row("WWB"), mode)
                engine.black_out = 5
                self.assertIsNone(engine.get_winner())
                engine.black_out = 6
                self.assertEqual(engine.get_winner(), winner)

    def test_pushing_the_king_off_wins(self):
        for mode in ("king", "hard"):
            with self.subTest(mode=mode):
                engine = position({(2, 0): WHITE, (3, 0): WHITE, (4, 0): BLACK_KING}, mode)
                engine.apply_group_move(((2, 0), (3, 0)), EAST)
                self.assertTrue(engine.is_game_over())
                self.assertEqual(engine.get_winner(), WHITE)


class EvaluationTests(SimpleTestCase):
    def score_for_black(self, engine):
        return MinimaxAI(engine).evaluate_board(BLACK)

    def test_capturing_raises_the_score_and_losing_a_marble_lowers_it(self):
        engine = position({(0, 0): BLACK, (1, 0): WHITE}, player=BLACK)
        even = self.score_for_black(engine)
        engine.white_out = 1
        self.assertGreater(self.score_for_black(engine), even)
        engine.white_out, engine.black_out = 0, 1
        self.assertLess(self.score_for_black(engine), even)

    def test_losing_the_king_is_worse_than_losing_five_marbles(self):
        engine = position({(0, 0): BLACK_KING, (1, 0): WHITE_KING}, "hard", BLACK)
        engine.black_out = 5
        five_marbles_down = self.score_for_black(engine)
        engine.black_out, engine.black_king_out = 1, True
        self.assertLess(self.score_for_black(engine), five_marbles_down)

    def test_a_king_is_scored_like_any_other_marble_of_its_colour(self):
        def score(own, theirs):
            return self.score_for_black(position({(0, 0): own, (3, 0): theirs}, "hard", BLACK))

        self.assertEqual(score(BLACK_KING, WHITE_KING), score(BLACK, WHITE))

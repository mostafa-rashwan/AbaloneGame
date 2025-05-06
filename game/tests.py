import random
import time
from unittest import mock

from django.test import SimpleTestCase

from .ai import LEVELS, MinimaxAI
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
        return MinimaxAI(engine).evaluate_board()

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
            marbles = {(-1, 0): BLACK, (0, 0): own, (1, 0): theirs}
            return self.score_for_black(position(marbles, "hard", BLACK))

        self.assertEqual(score(BLACK_KING, WHITE_KING), score(BLACK, WHITE))


def full_minimax(ai, depth):
    """Reference search without pruning, caching or a move limit."""
    engine = ai.engine
    if engine.get_winner():
        score = ai.evaluate()
        return score + depth if score > 0 else score - depth
    if depth == 0:
        return ai.evaluate()
    scores = []
    for move in engine.get_valid_moves():
        state = ai._save()
        ai._play(move)
        scores.append(full_minimax(ai, depth - 1))
        ai._restore(state)
    return max(scores) if engine.current_player == ai.player else min(scores)


class SearchTests(SimpleTestCase):
    def search(self, engine):
        ai = MinimaxAI(engine)
        ai.evaluate = ai.evaluate_board
        ai.branch_cap = None
        ai.deadline = float("inf")
        ai.table = {}
        return ai

    def test_alpha_beta_agrees_with_a_full_minimax(self):
        crowded = position({**row("WWWBB", start=0), (0, 1): BLACK, (1, 1): BLACK}, player=BLACK)
        king = position({**row("WW", start=2), (4, 0): BLACK_KING, (0, 0): BLACK, (-2, 0): WHITE_KING}, "hard", BLACK)
        for name, engine in {"crowded": crowded, "king in danger": king}.items():
            for depth in (1, 2, 3):
                with self.subTest(name, depth=depth):
                    ai = self.search(engine)
                    infinity = float("inf")
                    self.assertEqual(
                        ai._alphabeta(depth, -infinity, infinity, True), full_minimax(ai, depth)
                    )

    def test_takes_the_winning_push(self):
        for difficulty, mode, target in [("hard", "standard", WHITE), ("medium", "king", WHITE_KING)]:
            with self.subTest(difficulty):
                pieces = {(2, 0): BLACK, (3, 0): BLACK, (4, 0): target, (0, 3): BLACK_KING}
                if target != WHITE_KING:
                    pieces[(0, -3)] = WHITE
                engine = position(pieces, mode, BLACK)
                engine.white_out = 5
                engine.apply_group_move(*MinimaxAI(engine).get_ai_move(difficulty))
                self.assertEqual(engine.get_winner(), BLACK)

    def test_moves_its_king_out_of_a_losing_push(self):
        for difficulty, mode in [("medium", "king"), ("hard", "hard")]:
            with self.subTest(difficulty):
                engine = position(
                    {**row("WW", start=2), (4, 0): BLACK_KING, (-3, 0): WHITE_KING, (0, 3): BLACK},
                    mode, BLACK,
                )
                engine.apply_group_move(*MinimaxAI(engine).get_ai_move(difficulty))
                for move in engine.get_valid_moves():
                    after = GameEngine.load_state(engine.serialize_state())
                    after.apply_group_move(*move)
                    self.assertFalse(after.black_king_out)

    def test_running_out_of_time_still_gives_a_legal_move_and_keeps_the_board(self):
        engine = GameEngine("hard")
        before = engine.serialize_state()
        with mock.patch.dict(LEVELS["hard"], time_limit=0.05):
            started = time.perf_counter()
            move = MinimaxAI(engine).get_ai_move("hard")
        self.assertLess(time.perf_counter() - started, 0.5)
        self.assertEqual(engine.serialize_state(), before)
        self.assertIn(move, engine.get_valid_moves())

    def test_every_level_only_plays_legal_moves(self):
        random.seed(1)
        for difficulty, mode in [("easy", "standard"), ("medium", "king"), ("hard", "hard")]:
            with self.subTest(difficulty), mock.patch.dict(LEVELS[difficulty], time_limit=0.03):
                engine = GameEngine(mode)
                for _ in range(20):
                    self.assertTrue(engine.apply_group_move(*MinimaxAI(engine).get_ai_move(difficulty)))

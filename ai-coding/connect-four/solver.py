import time

from board import Player


TIME_LIMIT = 1.75

WIDTH = 7
HEIGHT = 6
STRIDE = HEIGHT + 1
CENTER_ORDER = (3, 2, 4, 1, 5, 0, 6)

WIN_SCORE = 100000

# All possible four-cell winning windows
WINDOWS = []

for c in range(WIDTH):
    for r in range(HEIGHT):
        # Vertical
        if r <= HEIGHT - 4:
            WINDOWS.append([
                (c * STRIDE) + r + i for i in range(4)
            ])

        # Horizontal
        if c <= WIDTH - 4:
            WINDOWS.append([
                ((c + i) * STRIDE) + r for i in range(4)
            ])

        # Diagonal /
        if c <= WIDTH - 4 and r <= HEIGHT - 4:
            WINDOWS.append([
                ((c + i) * STRIDE) + r + i
                for i in range(4)
            ])

        # Diagonal \
        if c <= WIDTH - 4 and r >= 3:
            WINDOWS.append([
                ((c + i) * STRIDE) + r - i
                for i in range(4)
            ])

WINDOW_MASKS = [
    sum(1 << p for p in window)
    for window in WINDOWS
]


class Solver:

    def __init__(self, board):
        self.board = board
        self.tt = {}
        self.start = 0
        self.nodes = 0

    def find_best_move(self):
        moves = self.board.valid_moves()

        if not moves:
            return None

        me = self.board.current_player
        opponent = Player.YELLOW if me == Player.RED else Player.RED

        # Convert board into bitboards.
        red = 0
        yellow = 0
        heights = []

        for col in range(WIDTH):
            h = self.board.column_height(col)
            heights.append(h)

            for row in range(h):
                bit = 1 << (col * STRIDE + row)

                if self.board.get_cell(row, col) == Player.RED:
                    red |= bit
                else:
                    yellow |= bit

        if me == Player.RED:
            my_bits, opp_bits = red, yellow
        else:
            my_bits, opp_bits = yellow, red

        # Immediate winning move.
        for col in moves:
            bit = 1 << (col * STRIDE + heights[col])

            if self.has_four(my_bits | bit):
                return col

        # Block an opponent's immediate winning move.
        for col in moves:
            bit = 1 << (col * STRIDE + heights[col])

            if self.has_four(opp_bits | bit):
                return col

        self.start = time.perf_counter()
        self.nodes = 0
        self.tt = {}

        best_move = min(moves, key=lambda c: abs(c - 3))

        # Iterative deepening.
        for depth in range(1, 10):
            try:
                score, move = self.root_search(
                    my_bits,
                    opp_bits,
                    heights,
                    moves,
                    depth
                )

                if move is not None:
                    best_move = move

                # A forced win has been found.
                if score >= WIN_SCORE - depth:
                    break

            except TimeoutError:
                break

        return best_move

    @staticmethod
    def has_four(bits):
        for shift in (1, 7, 6, 8):
            pairs = bits & (bits >> shift)

            if pairs & (pairs >> (2 * shift)):
                return True

        return False

    def check_time(self):
        self.nodes += 1

        if self.nodes & 511 == 0:
            if time.perf_counter() - self.start > TIME_LIMIT:
                raise TimeoutError

    def root_search(self, me, opp, heights, moves, depth):

        alpha = -WIN_SCORE * 2
        beta = WIN_SCORE * 2

        best_score = -WIN_SCORE * 2
        best_move = None

        key = (me, opp)
        tt_entry = self.tt.get(key)
        tt_move = tt_entry[2] if tt_entry else None

        ordered = sorted(
            moves,
            key=lambda c: (
                c != tt_move,
                abs(c - 3)
            )
        )

        for col in ordered:

            bit = 1 << (col * STRIDE + heights[col])

            new_me = me | bit
            new_heights = heights.copy()
            new_heights[col] += 1

            if self.has_four(new_me):
                score = WIN_SCORE + depth
            else:
                score = -self.negamax(
                    opp,
                    new_me,
                    new_heights,
                    depth - 1,
                    -beta,
                    -alpha
                )

            if score > best_score:
                best_score = score
                best_move = col

            alpha = max(alpha, score)

        return best_score, best_move

    def negamax(self, me, opp, heights, depth, alpha, beta):

        self.check_time()

        if depth == 0:
            return self.evaluate(me, opp)

        if sum(heights) == WIDTH * HEIGHT:
            return 0

        key = (me, opp)
        original_alpha = alpha

        entry = self.tt.get(key)
        tt_move = None

        if entry:
            stored_depth, stored_score, tt_move, flag = entry

            if stored_depth >= depth:
                if flag == 0:
                    return stored_score
                elif flag == 1:
                    alpha = max(alpha, stored_score)
                elif flag == 2:
                    beta = min(beta, stored_score)

                if alpha >= beta:
                    return stored_score

        moves = [
            c for c in CENTER_ORDER
            if heights[c] < HEIGHT
        ]

        if tt_move is not None:
            moves.sort(
                key=lambda c: c != tt_move
            )

        best_score = -WIN_SCORE * 2
        best_move = None

        for col in moves:
            bit = 1 << (col * STRIDE + heights[col])

            new_me = me | bit
            new_heights = heights.copy()
            new_heights[col] += 1

            if self.has_four(new_me):
                score = WIN_SCORE + depth
            else:
                score = -self.negamax(
                    opp,
                    new_me,
                    new_heights,
                    depth - 1,
                    -beta,
                    -alpha
                )

            if score > best_score:
                best_score = score
                best_move = col

            alpha = max(alpha, score)

            if alpha >= beta:
                break

        if best_score <= original_alpha:
            flag = 2
        elif best_score >= beta:
            flag = 1
        else:
            flag = 0

        self.tt[key] = (
            depth,
            best_score,
            best_move,
            flag
        )

        return best_score

    def evaluate(self, me, opp):

        score = 0

        # Center preference.
        center_mask = sum(
            1 << (3 * STRIDE + r)
            for r in range(HEIGHT)
        )

        score += 3 * (me & center_mask).bit_count()
        score -= 3 * (opp & center_mask).bit_count()

        # Evaluate four-cell windows.
        for mask in WINDOW_MASKS:
            my_count = (me & mask).bit_count()
            opp_count = (opp & mask).bit_count()

            if my_count and opp_count:
                continue

            if my_count:
                score += (1, 8, 60, 500)[my_count]

            elif opp_count:
                score -= (1, 8, 60, 500)[opp_count]

        return score
